"""Checks on generated unit vectors only. No external data or model needed."""

import unittest

import nexus_field as field
import numpy as np
from powers_schedule import ARMS, cross_ratio, grids, ledger, panel, trajectory


class Schedules(unittest.TestCase):
    def setUp(self):
        x = np.random.default_rng(4242).normal(size=(20, 16, 19))
        self.x = x / np.linalg.norm(x, axis=2, keepdims=True)
        self.g = self.x @ self.x.transpose(0, 2, 1)

    def test_increment_budget(self):
        plans = grids()
        half = plans["14"]
        np.testing.assert_array_equal(plans["14_reversed"], half[::-1])
        np.testing.assert_allclose(half[1:] / half[:-1], np.sqrt(2))
        self.assertAlmostEqual(
            ledger(half)["sample_sum"], (2**7.5 - 1) / (np.sqrt(2) - 1)
        )
        for h in plans.values():
            result = ledger(h)
            self.assertAlmostEqual(result["increment_sum"], 127)
            self.assertAlmostEqual(
                sum(result["mean_weights"]) + result["source_weight"], 1.0
            )

    def test_direct_in_ambient_space(self):
        for split, balanced in ARMS.values():
            a, b = split
            refs = self.x[:, a + b]
            prior = np.ones(len(a) + len(b))
            if balanced:
                prior[: len(a)] /= len(a)
                prior[len(a) :] /= len(b)

            def posterior(y, s, refs=refs, prior=prior):
                z = -s * np.square(refs - y[:, None, :]).sum(2) / 2
                w = prior * np.exp(z - z.max(1, keepdims=True))
                return w / w.sum(1, keepdims=True)

            for h in grids().values():
                y, s = self.x[:, 0], 1
                for step in h:
                    m = np.einsum("bij,bi->bj", refs, posterior(y, s))
                    y = (s * y + step * m) / (s + step)
                    s += step
                run = trajectory(self.g, split, balanced, h)
                for state, result in [(y, run), (self.x[:, 0], run["static"])]:
                    expected = posterior(state, 128)[:, len(a) :].sum(1)
                    np.testing.assert_allclose(
                        result["p"], expected, atol=1e-11, rtol=0
                    )
                self.assertGreaterEqual(run["growth"].min(), -1e-12)

    def test_cross_ratio_and_rank(self):
        _, got = cross_ratio(self.g)

        def distance(i, j):
            return np.linalg.norm(self.x[:, i] - self.x[:, j], axis=1)

        expected = distance(0, 1) * distance(6, 2) / (distance(0, 6) * distance(1, 2))
        np.testing.assert_allclose(got, expected, atol=1e-13, rtol=0)
        result = panel(self.g, np.ones(len(self.g)))
        self.assertGreater(result["cross_ratios"]["2"]["changed_among_valid"], 0)
        self.assertLess(result["cross_ratios"]["2"]["max_relative_error"], 1e-12)
        self.assertGreater(result["symmetric"]["14_reversed"]["changed_vs_7"], 0)
        for arm in result["pair"].values():
            self.assertEqual(arm["changed_vs_7"], 0)

    def test_repeated_points_excluded(self):
        self.x[0, 2] = self.x[0, 1]
        g = self.x @ self.x.transpose(0, 2, 1)
        for a in (1, np.sqrt(2), 2):
            valid, ratios = cross_ratio(field.lens(g, a))
            self.assertFalse(valid[0])
            self.assertEqual(len(ratios), len(g) - 1)
