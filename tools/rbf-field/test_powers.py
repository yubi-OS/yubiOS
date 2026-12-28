"""Regression checks for the two conversations and their SSM readout."""

import math
import unittest
from pathlib import Path

import numpy as np
import powers_reciprocal as reciprocal
import powers_series
import powers_stress
from nexus_field import load, read
from powers_panel import check
from powers_read import BOTH, ORIGINAL, readout, score

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/powers"


class Powers(unittest.TestCase):
    def test_log_mean_is_not_mean_log(self):
        a, b = np.array([[0.0, -1.0]]), np.array([[-0.25, -0.25]])
        self.assertLess(float((a - b).mean()), 0)
        self.assertGreater(reciprocal.gap(a, b, 128)[0], 0)
        for beta in (1, 2**0.5, 128):
            x = reciprocal.gap(a, b, beta)
            np.testing.assert_allclose(x, -reciprocal.gap(b, a, beta))
            np.testing.assert_allclose(x, reciprocal.gap(a - 3, b - 3, beta))
            np.testing.assert_allclose(x, reciprocal.gap(a[:, ::-1], b, beta))
        with self.assertRaises(ValueError):
            reciprocal.gap(a, b, 0)

    def test_calibrated_reciprocal(self):
        audit = reciprocal.workbook()
        self.assertEqual(audit["checks"], 2100)
        self.assertLess(audit["max_absolute_error_bits"], 1e-12)

    def test_workbook_prior_scaling(self):
        # Identical sources and keys give a known 8 versus 1 result at all steps.
        g = np.ones((3, 16, 16))
        for ratio in (1, 2**1.5, 4, 8, 12, 24):
            m = powers_stress.run(g, 1, ratio)
            np.testing.assert_allclose(m, ratio / (8 + ratio), atol=1e-13, rtol=0)
            np.testing.assert_allclose(
                m, powers_stress.run(g, 3, 3 * ratio), atol=1e-13, rtol=0
            )

    def test_geometric(self):
        data = powers_series.report()
        self.assertAlmostEqual(data["normalized_limit"], 1 + math.sqrt(2))
        self.assertAlmostEqual(data["normalized_at_64"], 1 + math.sqrt(2), places=8)
        self.assertAlmostEqual(data["continued_function"], -data["normalized_limit"])
        self.assertLess(data["positive_pole_in_damping_radius"], 1)
        self.assertLess(data["max_residual"], 1e-12)

    def test_complex(self):
        data = powers_series.report()["cycles"]
        for k, value in (
            ("i", 0.5),
            ("principal", (1 + math.sqrt(2)) / 2),
            ("negative", (1 - math.sqrt(2)) / 2),
        ):
            result = data[k]
            self.assertAlmostEqual(
                complex(*result["mean_partial_sums"]), complex(0.5, value)
            )
            self.assertAlmostEqual(complex(*result["cycle_sum"]), 0)
            d = [v["distance"] for v in result["abel"]]
            self.assertEqual(sorted(d, reverse=True), d)
        with self.assertRaises(ArithmeticError):
            powers_series.cycle(1j, 3)

    def test_unit_inputs(self):
        rows = load(ROOT / "panel.json")
        check(rows)
        with self.assertRaises(ValueError):
            check(rows[:-1])
        self.assertEqual(len({r["group"] for r in rows}), 64)

    def test_single_observation(self):
        obs, answers, gaps, _ = readout(ROOT)
        gram = read(ROOT)
        for i in (0, 53, 225, 511):
            item = obs[i]
            offset = np.array([item["offset"]])
            frozen = np.array([item["choices"]["q56"]])
            single, m, _ = score(gram[i : i + 1], offset, frozen)
            for k, gap in gaps.items():
                self.assertEqual(answers[k][i], single[k][0])
                self.assertAlmostEqual(gap[i], m[k][0], places=12)
            a, b = BOTH
            direct = np.mean(
                [gram[i, 0, j] - gram[i, 0, k] for j, k in zip(a, b, strict=True)]
            )
            self.assertAlmostEqual(m["matched"][0], direct + 2 * item["offset"])
        self.assertTrue(all(np.all((v >= 0) & (v < 9)) for v in answers.values()))

    def test_tie_and_identity(self):
        # Noncoincident keys orthogonal to the source give equal scores.
        g = np.eye(16)[None]
        for j in (0, 5):
            picks, gaps, _ = score(g, np.zeros(1), np.array([j]))
            self.assertTrue(all(v[0] == 0 for v in gaps.values()))
            self.assertTrue(all(v[0] == j for v in picks.values()))
        g[0, 0, 6] = g[0, 6, 0] = 0.025
        with self.assertRaises(ArithmeticError):
            score(g, np.zeros(1), np.array([0]))
        picks, gaps, _ = score(g, np.zeros(1), np.array([5]))
        self.assertAlmostEqual(gaps["pair"][0], -0.025)
        self.assertAlmostEqual(gaps["mean"][0], -0.025 / 6)
        self.assertEqual(picks["matched"][0], 5)
        self.assertEqual(set(ORIGINAL[0]) | {6}, set(range(1, 10)))
