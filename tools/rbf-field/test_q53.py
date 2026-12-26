"""Synthetic invariants, no network, private weights or evaluation outcomes."""

import unittest

import numpy as np
from q53_adapt import calibrate, explain, spans
from q53_audit import paired, stats
from q53_fit import choose_cut, partition
from q53_model import cues, features, standard, unit


class SemanticTests(unittest.TestCase):
    def test_components(self):
        fold, group = partition(
            [("Ada travels", "B"), ("c", "b"), ("aDA   Travels", "D"), ("f", "z")]
        )
        self.assertEqual(len(set(fold[:3])), 1)
        self.assertEqual(len(set(group[:3])), 1)
        self.assertNotEqual(fold[2], fold[3])

    def test_orientation(self):
        x, y = np.random.default_rng(2).normal(size=(2, 3, 1024))
        p = ["The cat ran."] * 3
        h = ["The cat did not run."] * 3
        f = features(p, h, x, y)
        g = features(h, p, y, x)
        np.testing.assert_array_equal(f["cosine"], g["cosine"])
        np.testing.assert_array_equal(f["contrast"][:, :1024], -g["contrast"][:, :1024])
        np.testing.assert_array_equal(f["contrast"][:, 1024:], g["contrast"][:, 1024:])
        for k, a in f.items():
            np.testing.assert_array_equal(
                a[:1], features(p[:1], h[:1], x[:1], y[:1])[k]
            )

    def test_identical_and_invalid(self):
        v = np.ones((1, 1024))
        self.assertTrue(
            np.all(features(["Hello"], ["Hello"], v, v)["contrast"][0, :1024] == 0)
        )
        for x in [v * 0, v * np.inf, v[:, :300]]:
            with self.assertRaises(ValueError):
                unit(x)
        with self.assertRaises(ValueError):
            cues("x", "")

    def test_constant_and_cut_ties(self):
        self.assertEqual(standard(np.ones(1), np.zeros(1), np.array([1e-6]))[0], 0)
        p = np.tile([0.7, 0.2, 0.1], (40, 1))
        y = np.zeros(40, int)
        y[-5:] = 1
        self.assertEqual(choose_cut(p, y), 1.01)
        y[-5] = 0
        self.assertEqual(choose_cut(p, y), 0.7)
        self.assertEqual(choose_cut(p[:29], y[:29]), 1.01)

    def test_bootstrap(self):
        score = paired([0, 0, 1, 1], {"same": np.zeros(4), "better": np.ones(4)})
        self.assertEqual(score["better"], [1.0, 1.0, 1.0])
        self.assertEqual(score["same"], [0.0, 0.0, 0.0])

    def test_confusion(self):
        s = stats(np.eye(3)[[0, 2, 2]], np.arange(3))
        self.assertEqual(s["hits"], 2)
        self.assertAlmostEqual(s["macroF1"], (1 + 2 / 3) / 3)

    def test_rank(self):
        y = np.tile(np.arange(3), 24)
        p = np.eye(3)[y] * np.repeat(np.arange(1, 25) / 25, 3)[:, None]
        p += (1 - p.sum(1, keepdims=True)) / 3
        np.testing.assert_allclose(calibrate(p, y), [0.08 + 0.92 / 3] * 3)
        np.testing.assert_array_equal(calibrate(p[:9], y[:9]), [0, 0, 0])
        with self.assertRaises(ValueError):
            calibrate(p[:2], y[:2])

    def test_candidate_set(self):
        w = {"center": np.zeros(1), "spread": np.ones(1), "beta": np.zeros((1, 3))}
        for bounds, expected in [
            ([0.5] * 3, "abstain"),
            ([0.1] * 3, "abstain"),
            ([0.4, 0.4, 0.1], "unknown"),
        ]:
            out = explain(np.zeros(1), dict(w, floors=np.array(bounds)))
            self.assertFalse(out["verified"])
            self.assertEqual(out["decision"], expected)
        self.assertEqual(spans("First. Next? First."), ["First.", "Next?"])
