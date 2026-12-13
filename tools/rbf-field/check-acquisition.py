"""Offline checks for Q19 queues, kernel residuals, controls and requested replies."""
from itertools import combinations
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

import acquisition as a


class TestAcquisition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        no_api = patch("urllib.request.urlopen", side_effect=AssertionError("network"))
        no_api.start()
        cls.addClassCleanup(no_api.stop)
        cls.report = a.study()

    def check_numbers(self, actual, saved):
        if isinstance(saved, dict):
            self.assertEqual(actual.keys(), saved.keys())
            for k in saved:
                self.check_numbers(actual[k], saved[k])
        elif isinstance(saved, list):
            for x, y in zip(actual, saved, strict=True):
                self.check_numbers(x, y)
        elif isinstance(saved, float):
            self.assertAlmostEqual(actual, saved, places=10)
        else:
            self.assertEqual(actual, saved)

    def test_replay_and_cost(self):
        self.check_numbers(self.report["results"], a.load(a.HERE / "results.json"))
        self.assertEqual(self.report["placebo"], a.load(a.HERE / "placebo.json"))
        rows = self.report["records"]
        for k, steps in self.report["results"]["policies"].items():
            for step in steps:
                picked = [r for r in rows if r["ranks"].get(k, 999) <= step["budget"]]
                self.assertEqual(len(picked), step["budget"])
                self.assertTrue(all(r["fused"] for r in picked))
                for j, arm in enumerate(a.ARMS):
                    delta = sum(int(r["fused"][j]==r["label"])-int(r["original"][j]==r["label"])
                                for r in picked)
                    self.assertEqual(delta, step[arm]["net"])
        self.assertEqual(sum(r["shared"] for r in rows), 93)

    def test_geometry(self):
        x = np.array([[1.,0.],[0.,1.],[1.,0.],[-1.,0.]])
        cos = a.class_alignment(x @ x.T, 2, np.array(["A","A"]), np.array(["A","A"]))
        np.testing.assert_allclose(cos, [2**-.5, -2**-.5])
        np.testing.assert_allclose(a.fuse(x[:1]*7,x[1:2]*2), [[2**-.5,2**-.5]])
        with self.assertRaises(ValueError):
            a.fuse(x[:1],x[-1:])

    def test_random_budget(self):
        change = np.array([1,0,1,-1,0,1])
        vals = [sum(s) for s in combinations(change, 3)]
        for target in set(vals):
            result = a.random_budget(change, 3, target)
            self.assertAlmostEqual(result["upper_p"], np.mean(np.array(vals)>=target))
            self.assertEqual(result["best_net"], max(vals))

    def test_two_round_blinding(self):
        _, x = a.challenge()
        batch = [dict(id=str(i), vector=v.tolist(), available=i!=2) for i,v in enumerate(x[:4])]
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            a.request_batch(batch, 2, "combined", folder / "ask")
            for item in batch:
                item["label"] = "Action"
            a.request_batch(batch, 2, "combined", folder / "labeled")
            q = a.load(folder / "ask/batch.json")
            self.assertEqual(q["requests"], a.load(folder / "labeled/batch.json")["requests"])
            self.assertNotIn("2", q["requests"])
            with self.assertRaises(ValueError):
                a.apply_batch(folder / "ask", [dict(id="2", text="unrequested")], folder / "bad")
            key = q["requests"][0]
            reply = dict(id=key, vector=x[7].tolist())
            a.apply_batch(folder / "ask", [reply], folder / "result")
            out = a.load(folder / "result/review.json")["records"]
            self.assertCountEqual([r["status"] for r in out],
                                  ["unavailable","missing","review","not requested"])
            self.assertEqual([r["id"] for r in out if "fused" in r], [key])
            self.assertEqual(q, a.load(folder / "ask/batch.json"))


if __name__ == "__main__":
    unittest.main()
