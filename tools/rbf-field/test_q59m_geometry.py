"""Synthetic tests. No held-out labels, raw inputs or credentials required."""

import json
import unittest

import numpy as np
from q59m_geometry import agreement, chart, field, spectral


def unit_rows(*dims):
    z = np.random.default_rng(59).normal(size=dims)
    return z / np.linalg.norm(z, axis=-1, keepdims=True)


class Geometry(unittest.TestCase):
    def test_query_independent_reference_fit(self):
        ref = unit_rows(64, 32)
        q = unit_rows(8, 32)
        tags = np.array([0, 1] * 32)
        a = chart(ref, np.vstack((q, q)), tags, np.repeat(q, 2, axis=0))
        b = chart(ref, np.vstack((q, -q)), tags, q)
        self.assertEqual(a["reference_prefixes"], b["reference_prefixes"])
        self.assertEqual(a["gallery"]["depth"], b["gallery"]["depth"])
        self.assertEqual(a["same_prefix_across_negation"], 8)
        self.assertEqual(a["posthoc_pc1"]["query_hits"], 8)
        self.assertEqual(a["posthoc_pc1"]["prose"]["hits"], 8)
        self.assertEqual(a["posthoc_pc1"]["prose"]["both_correct"], 0)
        self.assertIsNone(a["posthoc_pc1"]["polarity_difference_energy_share"])
        self.assertLessEqual(b["posthoc_pc1"]["polarity_difference_energy_share"], 1)
        self.assertEqual(a["rotation"]["common_changes"], 0)
        self.assertLessEqual(
            a["gallery"]["0"]["native_retained"], a["gallery"]["1"]["native_retained"]
        )
        json.dumps(a, allow_nan=False)

    def test_signed_polarity_and_swap(self):
        x = np.ones((32, 2, 2, 4))
        x[:, :, 1] *= -1
        a = spectral(x)
        self.assertEqual(a["cubes"], 64)
        self.assertEqual(a["both_polarities_correct"], 256)
        self.assertEqual(a["polarity_odd_share"], 0)
        self.assertEqual(a["affirmative"]["pure_role"], 1)
        x[:, 1] *= -1
        b = spectral(x)
        self.assertEqual(b["polarity_odd_share"], 1)
        self.assertEqual(b["negative"]["pure_role"], 1)
        self.assertEqual(b["role_changes_on_negation"], 256)
        self.assertEqual(b["negative_hits"], 0)
        self.assertEqual(b["inverted_negative_hits"], 256)
        self.assertEqual(b["inverted_power_error"], 0)
        json.dumps(b, allow_nan=False)
        with self.assertRaises(ValueError):
            spectral(np.zeros(15))

    def test_field_and_fixed_cosines(self):
        z = unit_rows(8, 16, 32)
        r = field(z @ z.transpose(0, 2, 1), np.array([1, -1] * 4))
        self.assertLess(r["max_ratio_error"], 1e-12)
        fixed = r["fixed_cosines"]
        for prior in ("direction", "caption"):
            self.assertEqual(len({m[prior]["static"] for m in fixed.values()}), 1)
        self.assertLess(fixed["orthogonal"]["rho"], fixed["aligned"]["rho"])
        self.assertEqual(r["lens"]["native"]["matched"]["total_steps"], 56)
        json.dumps(r, allow_nan=False)

    def test_dependence_within_cells(self):
        cells = [(0, False, 1, 1, 1)] * 4
        a = agreement(cells, [[1, 1, -1, -1]] * 3)
        self.assertEqual(a["variance_ratio"], 3)
        self.assertEqual(a["wrong_unanimous"], 2)
        self.assertEqual(a["independent_wrong_expected"], 0.5)
        self.assertEqual(a["expected_unanimous_after_noise"], 2)
        self.assertEqual(a["expected_correct_after_noise"], 2)
        cells[2:] = [(0, True, 1, 1, 1)] * 2
        b = agreement(cells, [[1, 1, -1, -1]] * 3)
        self.assertIsNone(b["variance_ratio"])
        self.assertEqual(b["independent_wrong_expected"], 2)
        c = agreement(cells, [[1] * 4, [1] * 4, [-1] * 4])
        self.assertAlmostEqual(c["expected_correct_after_noise"], 8 / 3)
        with self.assertRaises(ValueError):
            agreement(cells, [[1, 1, 0, 0]] * 3)
