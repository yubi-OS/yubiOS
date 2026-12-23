import importlib
import unittest
import io
import json
import sys
from unittest.mock import patch
from contextlib import redirect_stdout
from pathlib import Path
import tempfile

import numpy as np

import relations as r
from relations import data

run = importlib.import_module("relation-run")


class Relations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reader = r.Reader()

    def test_separation(self):
        forms = set()
        names = set()
        for split in data.SPLITS:
            people = set(data.roster(split))
            self.assertFalse(names & people)
            names.update(people)
            batch = set()
            for text, x, v, y in data.rows(split):
                key = r.probes(text, (x, y))[0]
                self.assertNotIn(key, forms)
                batch.add(key)
            forms.update(batch)
            self.assertEqual(
                len(batch), {"train": 72, "dev": 24, "test": 24, "q40": 12}[split]
            )
        self.assertEqual(self.reader.source.s.shape, (72, 1024))

    def test_no_target_or_other_row(self):
        texts, x, names, anchors = r.inputs("test")
        locked = data.read(data.DATA / "predictions.json")["test"]
        for i in (0, 49, 231):
            a = run.one(self.reader, texts[i], x[i], names[::-1], anchors)
            self.assertEqual(a["arms"], locked[i]["arms"])
            self.assertEqual(a["ask"], locked[i]["ask"])

    def test_odd_under_slot_order(self):
        for text in r.inputs("test")[0]:
            pair = r.bind(text, data.roster("test"))
            a, u, g = self.reader.source.infer(text, pair, self.reader.bank)
            b, v, h = self.reader.source.infer(text, pair[::-1], self.reader.bank)
            self.assertEqual(a, b)
            np.testing.assert_allclose(u, v, atol=1e-10)
            for key in g:
                self.assertAlmostEqual(g[key], -h[key], places=10)
            self.assertIsNone(a["symmetric"])

    def test_rename_and_swap(self):
        for text, a, _, b in data.rows("test"):

            def predict(t, n):
                return self.reader.source.infer(t, r.bind(t, n), self.reader.bank)[0][
                    "combined"
                ]

            original = predict(text, [a, b])
            new = text.replace(a, "Zed").replace(b, "Alix")
            p = predict(new, ["Zed", "Alix"])
            swapped = predict(
                new.replace("Zed", "Sam").replace("Alix", "Zed").replace("Sam", "Alix"),
                ["Zed", "Alix"],
            )
            rename = {a: "Zed", b: "Alix"}
            self.assertIsNotNone(p)
            self.assertEqual(p, [rename.get(t, t) for t in original])
            self.assertEqual(swapped, p[::-1])

    def test_pooled_swap(self):
        texts, x, names, anchors = r.inputs("test")
        z, s, d = r.project(x[0], anchors)
        _, rev, neg = r.project(
            x[0], anchors.reshape(-1, 2, 1024)[:, ::-1].reshape(-1, 1024)
        )
        np.testing.assert_allclose(s, rev)
        np.testing.assert_allclose(r.odd(s, d), -r.odd(rev, neg))

    def test_bad_inputs(self):
        for t in (
            "Asha pays Asha.",
            "Asha never pays Ravi.",
            "Asha pays Ravi and Mei.",
            "Ravi was not paid by Mei.",
            "Mei pays.",
            "Asha meets Ravi?",
            "Mei pays Sam.",
        ):
            with self.assertRaises(ValueError):
                r.bind(t, data.roster("test"))
        for names in (["Alex"], ["Alex", "Alex"], ["Robin", "Alex"]):
            with self.assertRaises(ValueError):
                r.roster(names)
        for x in ([0] * 1024, [1] * 1023, [np.inf] * 1024):
            with self.assertRaises(ValueError):
                r.vector(x)
        with self.assertRaises(ValueError):
            r.read_bank(data.DATA, "markers", data.marker_texts()[::-1])

    def test_custom_receipts(self):
        texts, x, names, anchors = r.inputs("q40")
        text = texts[0]
        q = dict(names=names, text=text)
        markers = list(r.probes(text, r.bind(text, names)))
        self.assertFalse(any(name in s for name in names for s in markers))
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)

            def write(seq, rows):
                raw = np.stack(rows).astype("<f4").tobytes()
                (folder / "input.f32").write_bytes(raw)
                data.save(
                    folder / "input-receipt.json",
                    dict(
                        model="@cf/baai/bge-m3",
                        shape=[len(seq), 1024],
                        sha256=data.digest(raw),
                        texts=seq,
                    ),
                )

            vectors = [self.reader.bank[t] for t in markers]
            write(markers, vectors)
            only = run.source_only(self.reader, text, names, folder)
            write(run.request(text, names), [x[0], *anchors, *vectors])
            entire = run.custom(self.reader, q, folder)
            self.assertEqual(only["combined"], entire["combined"])
            self.assertEqual(only["verified"], False)
            write(data.anchors(names), anchors)
            raw = run.custom(
                self.reader, dict(names=names, vector=x[0].astype("<f4")), folder
            )
            self.assertEqual(raw["prior"], entire["prior"])
            with self.assertRaises(ValueError):
                run.custom(self.reader, q, folder)

    def test_conflicting_evidence_is_deferred(self):
        sentence = "Asha went down the path after Ravi."
        z = run.assess(self.reader, sentence, ("Asha", "Ravi"), self.reader.bank)
        self.assertFalse(z["agreement"])
        self.assertEqual(z["status"], "defer")
        self.assertIsNone(z["suggestion"])

    def test_similar_names_are_distinct(self):
        text = "Eva is the one Evan called."
        self.assertEqual(
            r.probes(text, r.bind(text, ["Eva", "Evan"])),
            ("Robin is the one Taylor called.", "Taylor is the one Robin called."),
        )
        t = importlib.import_module("relation-transfer")
        for q, a, v, b in t.rows():
            self.assertEqual(set(r.bind(q, t.NAMES)), {a, b})

    def test_cli(self):
        for panel in ("test", "q40", "transfer"):
            buf = io.StringIO()
            with patch.object(
                sys, "argv", ["relation-run.py", "demo", panel, "2", "--source"]
            ), redirect_stdout(buf):
                run.main()
            result = json.loads(buf.getvalue())
            self.assertFalse(result["verified"])
            self.assertIn("observed", result)

    def test_advisory(self):
        texts, x, names, anchors = r.inputs("q40")
        v = run.review(self.reader, x[0], names, anchors, texts[0], self.reader.bank)
        self.assertFalse(v["verified"])
        self.assertEqual(v["status"], "needs_review")
        self.assertEqual(v["proposed_text"], " ".join(v["suggestion"]) + ".")
        self.assertEqual(
            run.review(
                self.reader, x[0], names, anchors, "Alex never advises Jordan.", {}
            )["status"],
            "abstain",
        )


if __name__ == "__main__":
    unittest.main()
