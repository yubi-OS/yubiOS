"""Small ambient-coordinate controls for the prior sweep."""

import unittest

import numpy as np
from nexus_field import BOTH, ORIGINAL
from turn_field import crossings, field, inputs, terms


class PriorSweep(unittest.TestCase):
    def setUp(self):
        raw = np.random.default_rng(1102).normal(size=(8, 16, 15))
        raw[:, :, 0] += 12
        self.x = raw / np.linalg.norm(raw, axis=2, keepdims=True)
        self.gram = self.x @ self.x.transpose(0, 2, 1)
        self.steps = np.diff(np.exp2(np.arange(15) / 2))

    def test_ambient_replay(self):
        for split in (ORIGINAL, BOTH):
            a, b = split
            keys = self.x[:, a + b]
            prior = np.array([1.0] * len(a) + [np.sqrt(8)] * len(b))
            for gain in (0, 0.25, 1):
                source = self.x[:, 0]
                state, s = source, 1
                for h in self.steps:
                    weights = prior * np.exp(
                        -s * np.sum((state[:, None] - keys) ** 2, axis=2) / 2
                    )
                    weights /= weights.sum(1, keepdims=True)
                    mean = np.einsum("bij,bi->bj", keys, weights)
                    state = (s * state + h * (gain * mean + (1 - gain) * source)) / (
                        s + h
                    )
                    s += h
                end = prior * np.exp(
                    -s * np.sum((state[:, None] - keys) ** 2, axis=2) / 2
                )
                odds = np.log(end[:, len(a) :].sum(1) / end[:, : len(a)].sum(1))
                calc = field(
                    inputs(self.gram, split), np.log(np.sqrt(8)), self.steps, gain
                )
                np.testing.assert_allclose(odds, calc, atol=1e-11, rtol=0)

    def test_slope(self):
        data = inputs(self.gram, ORIGINAL)
        for gain in (0, 0.5, 1):
            t = crossings(data, self.steps, gain)
            value, deriv = field(data, t, self.steps, gain, slope=True)
            delta = 1e-5
            diff = field(data, t + delta, self.steps, gain) - field(
                data, t - delta, self.steps, gain
            )
            np.testing.assert_allclose(diff / (2 * delta), deriv, atol=1e-8, rtol=1e-8)
            np.testing.assert_allclose(value, 0, atol=1e-10)
            if gain == 0:
                np.testing.assert_allclose(deriv, 1, atol=1e-12)

    def test_common_keys(self):
        for split in (ORIGINAL, BOTH):
            baseline = inputs(np.ones_like(self.gram), split)
            t = crossings(baseline, self.steps)
            np.testing.assert_allclose(
                np.exp(t), len(split[0]) / len(split[1]), atol=1e-12
            )

    def test_duplicate_invariance(self):
        a, b = ORIGINAL
        data = inputs(self.gram, ORIGINAL)
        t = crossings(data, self.steps)
        for k in (2, 3):
            many = inputs(self.gram, (a * k, b))
            for s in (0, 4, 14):
                expected = field(data, t, self.steps[:s])
                actual = field(many, t + np.log(k), self.steps[:s])
                np.testing.assert_allclose(expected, actual, atol=1e-12)
        audit = terms(self.gram, t, self.steps)
        self.assertLess(audit["residual"].max(), 1e-10)
        self.assertGreaterEqual(audit["kl_subtracted"].min(), -1e-12)
