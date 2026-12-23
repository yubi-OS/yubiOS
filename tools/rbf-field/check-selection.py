"""Q18 deterministic replay, feature identities, pairing and decision isolation."""
from itertools import combinations
from unittest.mock import patch
import unittest
import numpy as np

import selection as s
from route import measure, reference_bank


class SelectionReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard = patch("urllib.request.urlopen", side_effect=AssertionError("network"))
        guard.start()
        cls.addClassCleanup(guard.stop)
        cls.bank, cls.labels, cls.terms, cls.field = s.datasets()
        cls.fitted = s.train(cls.bank, cls.labels, cls.terms)
        cls.fresh = s.challenge()

    def score(self, rows, vectors):
        return s.evaluate(rows, vectors, self.bank, self.labels, self.fitted)

    def compare(self, actual, saved):
        if isinstance(saved, dict):
            self.assertEqual(actual.keys(), saved.keys())
            for key in saved:
                self.compare(actual[key], saved[key])
        elif isinstance(saved, float):
            self.assertAlmostEqual(actual, saved, places=10)
        else:
            self.assertEqual(actual, saved)

    def test_replay(self):
        saved = s.load(s.HERE / "model.json")
        for key in ("features", "folds", "training", "reference_sha256"):
            self.assertEqual(saved[key], self.fitted[key])
        for kind, model in saved["models"].items():
            for key, value in model.items():
                np.testing.assert_allclose(value, self.fitted["models"][kind][key], atol=2e-4)
        results = s.load(s.HERE / "results.json")
        for name, dataset in (("properties", self.fresh), ("field", self.field)):
            actual = self.score(*dataset)["metrics"]
            self.compare(actual, results[name])
            for key in s.MODELS:
                m = actual[key]
                self.assertEqual(m["forced_correct"], actual["native"] + m["repairs"] - m["harms"])
                self.assertEqual(m["missed"] + m["repairs"], actual["powered_only"])
                self.assertLessEqual(m["forced_correct"], actual["oracle"])
                self.assertEqual(m["accepted_correct"] + m["errors_left"], m["accepted"])

    def test_walsh_and_angular(self):
        signs = np.where(np.arange(256)[:, None] >> np.arange(8) & 1, 1., -1.)
        for degree, approx in enumerate(s.walsh(signs.sum(1)), 1):
            modes = [signs[:, c].prod(1) for c in combinations(range(8), degree)]
            np.testing.assert_allclose(approx, np.mean(modes, axis=0), atol=1e-14)
        np.testing.assert_allclose(s.angular(np.array([[1.,0,0], [-1.,0,0], [0.,0,0]]),1),
                                   [[-1.], [0.]])

    def test_blind_single_query_and_reference_compatibility(self):
        rows, x = self.fresh
        batch = self.score(rows, x)["records"]
        self.assertEqual(len(set(r["text"] for r in rows)), len(rows))
        refs = [r for r in reference_bank()[0] if r["split"] == "reference"]
        original, _ = measure(refs, x, self.bank)
        for r, view in zip(batch, original, strict=True):
            for arm in ("native", "powered"):
                self.assertEqual(r[arm]["family"], view[arm]["family"])
                self.assertAlmostEqual(r[arm]["features"]["gap"], view[arm]["margin"])
        for i in (0, 55, 194):
            single = self.score([dict(id="different")], x[i:i+1])
            self.assertNotIn("metrics", single)
            r = single["records"][0]
            for key in ("forced", "action", "candidate"):
                self.assertEqual(r[key], batch[i][key])
            for arm in ("native", "powered"):
                self.assertAlmostEqual(r[arm]["support"], batch[i][arm]["support"], places=9)

    def test_ties_and_shared_failures(self):
        winners = np.array([["A","B"], ["B","B"], ["B","C"]])
        values = np.array([[[0.],[0.]], [[0.],[2.]], [[-3.],[-2.]]])
        model = dict(slopes=[1.], intercept=0, mean=[0.], scale=[1.], cutoff=.4)
        _, switch, defer = s.decision(winners, values, model)
        np.testing.assert_array_equal(switch, [False, False, True])
        np.testing.assert_array_equal(defer, [False, False, True])
        self.assertEqual(s.paired(np.array([[False,False]]))["oracle"], 0)


if __name__ == "__main__":
    unittest.main()
