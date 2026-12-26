"""Synthetic controls for matched calibration. No held-out embeddings needed."""

import unittest

import numpy as np
from q57_compare import _calibrate, _counts, _metrics, _predict, _truth, alternatives


class ComparisonTests(unittest.TestCase):
    def test_unbought_clock_is_neutral(self):
        f = {"verb": "send", "item": "maps", "count": 3, "negative": False}
        a = {"f": f, "names": ("A", "B")}
        b = {"f": {**f, "negative": True}, "names": ("A", "B")}
        c = {"f": {**f, "verb": "lend"}, "names": ("A", "B")}
        ar = (np.array([0.0, 1.0]), 0.2)
        br = (np.array([1.0, 0.0]), 0.3)
        edges = {(0, 1): {"sim": 0.3}, (0, 2): {"sim": 0.8}}
        profiles = [a, b, c]
        scores = alternatives(profiles, [ar, None, br], edges)
        self.assertEqual(scores["type"], {(0, 1): 3.3, (0, 2): 0.8})
        self.assertEqual(scores["type"][0, 1], scores["clock_type"][0, 1])
        self.assertLess(scores["clock_type"][0, 2], 0)
        eq = alternatives(profiles, [ar, ar, None], edges)
        self.assertGreater(eq["clock_type"][0, 1], scores["clock_type"][0, 1])

    def test_false_link_cap_retains_best_feasible_recall(self):
        truth = {0: "A", 1: "A", 2: "B", 3: "C", 4: "D", 5: "D"}
        scores = {"cosine": {(0, 1): 0.97, (2, 3): 0.85, (4, 5): 0.7}}
        calibration = [(truth, list(range(6)), scores)]
        threshold, c = _calibrate(calibration, "cosine", 0)
        self.assertGreaterEqual(threshold, 0.85)
        self.assertEqual((c["true"], c["false"]), (1, 0))
        lower, c = _calibrate(calibration, "cosine", 1)
        self.assertLess(lower, threshold)
        self.assertEqual((c["true"], c["false"]), (2, 1))
        # A frozen threshold cannot protect against drift on a new sample.
        trial = _predict(6, {(2, 3): 0.999}, threshold)
        self.assertEqual(_counts(truth, trial)["false"], 1)

    def test_induced_singletons_and_missing_edges(self):
        rows = [
            {"family": k, "event": i}
            for i, k in enumerate(("hidden", "dispute", "repeat", "chain", "chain"))
        ]
        rows[-1]["event"] = 3
        truth = _truth(rows)
        self.assertEqual(set(truth), {2, 3, 4})
        metrics = _metrics(_counts(truth, [0, 1, 0, 2, 3]))
        self.assertEqual(metrics["no_match_recall"], 1)
        self.assertEqual(metrics["no_match_precision"], 1 / 3)
        self.assertEqual(metrics["recall"], 0)
        self.assertIsNone(metrics["precision"])
        labels = _predict(5, {(2, 3): 0.8, (3, 4): 0.9}, 0.75)
        self.assertNotEqual(labels[2], labels[4])

    def test_tie_keeps_separate(self):
        self.assertEqual(_predict(2, {(0, 1): 0.8}, 0.8), [0, 1])


if __name__ == "__main__":
    unittest.main()
