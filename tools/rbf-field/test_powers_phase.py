"""Synthetic, label-controlled tests for the post hoc phase audit."""

import json
import unittest
from itertools import product

import numpy as np
from powers_phase import GRAY, report, spectrum


def sample():
    return [
        {
            "group": f"g{g:02}",
            "role": y,
            "voice": v,
            "position": p,
            "signals": {"q56": y, "pair": p, "matched": y * p, "returned": 0.0},
        }
        for g, y, v, p in product(range(64), (1, -1), (1, -1), (1, -1))
    ]


class TestPowersPhase(unittest.TestCase):
    def test_square_and_log_interaction(self):
        x = np.array([2 + 3 * v - 4 * p + v * p for v, p in GRAY])
        r = spectrum(np.tile(x, (2, 2, 1)), "position")
        np.testing.assert_allclose(r["c4_share"], np.array([4, 12.5, 1, 12.5]) / 30)
        a, b, c, d = np.exp(x)
        self.assertAlmostEqual(np.log((a / b) / (d / c)), 4)
        self.assertLess(max(r["max_abs_errors"].values()), 1e-12)

    def test_which_bit_is_held_fixed(self):
        ans = report(sample())
        for key, expected in [("pair", 0), ("matched", 1)]:
            self.assertAlmostEqual(ans[key]["position"]["c8_odd_share"], expected)
            self.assertAlmostEqual(ans[key]["mention"]["c8_odd_share"], 1 - expected)
        self.assertAlmostEqual(
            ans["matched"]["position"]["walsh_share"]["role_position"], 1
        )
        self.assertAlmostEqual(ans["matched"]["mention"]["walsh_share"]["mention"], 1)
        self.assertEqual(ans["matched"]["truth_cosine"], 0)

    def test_power_loses_whole_block_sign(self):
        s = report(sample())["q56"]
        self.assertEqual(
            (s["hits"], s["ties"], s["alternating_flip_hits"]), (512, 0, 256)
        )
        self.assertEqual(s["truth_cosine"], 1)
        self.assertEqual(s["fair_flip_mean_sd"], 0.125)
        self.assertEqual(s["alternating_flip_power_error"], 0)
        self.assertAlmostEqual(s["position"]["c8_odd_share"], 1)
        self.assertEqual(s["position"]["c4_undefined_circle"], 128)

    def test_constant_and_zero(self):
        y = spectrum(np.full((64, 2, 4), 0.1), "position")
        self.assertEqual(y["c4_undefined_circle"], 128)
        ans = report(sample())["returned"]
        self.assertIsNone(ans["position"]["c8_share"])
        self.assertIsNone(ans["truth_cosine"])
        self.assertEqual(ans["ties"], 512)
        json.dumps(ans, allow_nan=False)

    def test_reordering(self):
        rng = np.random.default_rng(56)
        data = sample()
        for row in data:
            row["signals"]["pair"] = rng.normal()
        ref = report(data)
        rng.shuffle(data)
        self.assertEqual(report(data), ref)
        pos = ref["pair"]["position"]
        low, high = pos["c8_first_pair_range"]
        self.assertGreater(high, low)
        self.assertLess(max(pos["max_abs_errors"].values()), 1e-12)
        self.assertAlmostEqual(sum(pos["walsh_share"].values()), 1)

    def test_bad_cells(self):
        data = sample()
        with self.assertRaisesRegex(ValueError, "complete"):
            report(data[:-1])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            report(data + data[:1])
        data[0]["signals"]["returned"] = np.nan
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            report(data)
        data[0]["position"] = 0
        with self.assertRaisesRegex(ValueError, "signed"):
            report(data)
