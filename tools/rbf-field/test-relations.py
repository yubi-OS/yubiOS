import importlib
import unittest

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
