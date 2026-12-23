import importlib
import json
import unittest
import hashlib
from pathlib import Path
import tempfile

import numpy as np
import torch

import grounded as g
from reciprocal import direction

run = importlib.import_module("grounded-run")
reverse = importlib.import_module("grounded-reverse")


class TestGrounded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.readers = [g.Grounded(a) for a in "DE"]
        cls.v = run.example()["vector"]
        cls.source = dict(vector_sha256=g.fingerprint(cls.v), source="test")
        cls.card = dict(
            cls.source,
            concepts=["Eloise", "Jo"],
            templates=["{0} pays {1}.", "{1} pays {0}."],
        )

    def test_abstain(self):
        for r in self.readers:
            for ev in (None, {}, self.card):
                self.assertEqual(r.respond(self.v, ev)["status"], "abstain")

    def test_reject_malformed_or_conflicting(self):
        for change in (
            dict(verified=True),
            dict(verified=[0, 1]),
            dict(verified=-1),
            dict(verified=0, source=" "),
            dict(verified=0, a=1, b=2),
            dict(verified=0, templates=["{0} {0}", "{1} {0}"]),
            dict(verified=0, templates=["{0.__class__} {1}", "{1} {0}"]),
        ):
            with self.assertRaises(ValueError):
                self.readers[0].respond(self.v, dict(self.card, **change))
        with self.assertRaises(ValueError):
            json.loads('{"a":1,"a":2}', object_pairs_hook=g.unique)

    def test_input_binding(self):
        with self.assertRaises(ValueError):
            self.readers[0].respond(self.v[::-1], dict(self.card, verified=0))
        for v in ([0] * 1024, [1] * 1023, [np.nan] * 1024, [np.inf] * 1024):
            with self.assertRaises(ValueError):
                g.fingerprint(v)

    def test_amounts(self):
        for bad in (0, False, -1, 0.1, "1/0", "3e9", "0", "nan", "1/2/3"):
            with self.assertRaises(ValueError):
                g.amount(bad)
        for r in self.readers:
            for a, b, sgn in [
                ("1/8", "0.125", 0),
                ("12", "1/12", -1),
                ("9007199254740992", "9007199254740993", 1),
            ]:
                z = r.respond(self.v, dict(self.source, a=a, b=b))
                self.assertEqual(z["status"], "derived")
                self.assertEqual(direction(z["text"]), sgn)
                self.assertEqual(len(z["scores"]), 2)

    def test_copy_exact_roles(self):
        for r in self.readers:
            for i, text in enumerate(["Eloise pays Jo.", "Jo pays Eloise."]):
                z = r.respond(self.v, dict(self.card, verified=i))
                self.assertEqual(z["text"], text)
                self.assertEqual(z["status"], "supplied")

    def test_order_equivariance(self):
        lines = g.expand(self.card["concepts"], self.card["templates"])
        for r in self.readers:
            a = r.scores([self.v], lines, self.card["concepts"])
            b = r.scores([self.v], lines[::-1], self.card["concepts"][::-1])
            np.testing.assert_allclose(a, b[:, ::-1])

    def test_reversal_audit(self):
        r = self.readers[1]
        ev = run.example()["evidence"]
        texts = [
            r.respond(self.v, dict(ev, a=a, b=b))["text"] for a, b in [(1, 8), (8, 1)]
        ]
        saved = run.read(g.DATA / "counter-receipt.json")["texts"]
        raw = (g.DATA / "counter.f32").read_bytes()
        subset = b"".join(
            raw[i * 4096 : (i + 1) * 4096] for i in map(saved.index, texts)
        )
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "audit.f32").write_bytes(subset)
            (folder / "audit-receipt.json").write_text(
                json.dumps(
                    dict(
                        model="@cf/baai/bge-m3",
                        texts=texts,
                        shape=[2, 1024],
                        sha256=hashlib.sha256(subset).hexdigest(),
                    )
                )
            )
            outcome = g.audit_return(r.reader.frame, *texts, folder)
            expected = run.read(g.DATA / "reversal-results.json")["E"]["original"]
            for name, v in outcome.items():
                self.assertTrue(v["agrees"])
                self.assertAlmostEqual(
                    v["corrected"], expected[name]["corrected_margins"][0]
                )
            with self.assertRaises(ValueError):
                g.audit_return(r.reader.frame, *texts[::-1], folder)

    def test_roles(self):
        r = self.readers[0]
        for x, y in [("Alex", "Jordan"), ("Jordan", "Alex")]:
            z = r.respond(self.v, dict(self.source, actor=x, verb="pays", patient=y))
            self.assertIn(z["text"], [f"{x} pays {y}.", f"{y} is paid by {x}."])
            self.assertEqual(z["facts"]["actor"], x)
        for x, y in [("Alex", "alex"), ("Alex.", "Jordan")]:
            with self.assertRaises(ValueError):
                g.action(x, "pays", y)

    def test_pinned_example(self):
        saved = run.read(g.DATA / "example.json")
        self.assertEqual(run.example()["evidence"], saved["evidence"])
        self.assertEqual(
            g.fingerprint(saved["vector"]), saved["evidence"]["vector_sha256"]
        )

    def test_controls(self):
        m = reverse.score.metrics()
        for a in "DE":
            self.assertEqual(m[a]["facts"]["supplied"], 24)
            self.assertEqual(m[a]["facts"]["flipped_correct"], 0)
            self.assertEqual(m[a]["workbook"], 70)
            for k in ("q15", "q16"):
                for key in ("ordered", "reversed"):
                    s = m[a][k][key]
                    self.assertEqual(
                        (s["sides"], s["swaps"], s["equality"]), (6, 3, True)
                    )


if __name__ == "__main__":
    unittest.main()
