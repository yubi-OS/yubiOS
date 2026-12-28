"""Small synthetic checks. No embedding service or private batches needed."""

import unittest

import numpy as np
from q56_select import ANCHOR
from q60_geometry import agreement, chart, field, scope, signed, spectral


class Geometry(unittest.TestCase):
    def test_actor_convention_and_anchor(self):
        c = np.zeros(9)
        c[5] = 0.25
        r = c.copy()
        r[8] = 0.75
        # Alphabetically later actor on the side with eight captions.
        self.assertEqual(
            signed(-1, -1, c, r), {"cosine": 0.25, "q56": -0.5, "joint60": 1}
        )
        with self.assertRaisesRegex(ValueError, "tied"):
            signed(-1, 0, c, r)
        c[7] = ANCHOR
        with self.assertRaisesRegex(ValueError, "anchor"):
            signed(1, 1, c, r)

    def test_scope_on_orthogonal_edits(self):
        target = np.tile(np.repeat([0, 1], 8), 2)
        bg = np.arange(32) >= 16
        x = np.column_stack((target, bg))
        edit = np.column_stack((target, ~bg))
        pc1 = np.column_stack((bg, ~bg))
        s = scope(x, edit, bg, pc1, np.array([0.5, 0]), np.array([1, 0]))
        self.assertEqual(s["quartets"], 16)
        self.assertEqual(s["mean_edit_cosine"], 0)
        self.assertEqual(s["target_shift_by_background"], [1, 1])
        self.assertEqual(s["background_shift_by_target"], [0, 0])
        self.assertEqual(s["polarity_head"], {"clear": 32, "denied": 32, "changed": 0})
        self.assertEqual(s["pc1"], {"clear": 16, "denied": 16, "changed": 32})
        # A different shared offset in the two events makes the pooled
        # threshold impossible without destroying the within-event signal.
        bias = np.column_stack((bg * 2, np.zeros(len(bg))))
        d = scope(x + bias, edit + bias, bg, pc1, np.array([0.5, 0]), np.array([1, 0]))
        self.assertEqual(d["separated_quartets"], 16)
        self.assertEqual(d["minimum_quartet_gap"], 1)
        self.assertEqual(d["pooled_gap"], -1)
        with self.assertRaisesRegex(ValueError, "degenerate"):
            scope(x, x, bg, pc1, np.array([0.5, 0]), np.array([1, 0]))

    def test_moving_queries_do_not_refit_the_chart(self):
        rng = np.random.default_rng(68)
        ref = rng.normal(size=(64, 32))
        labels = np.arange(len(ref)) % 2
        x = ref[:16]
        base, bits = chart(ref, labels, x, x)
        changed, new = chart(ref, labels, x, -x)
        self.assertEqual(base, changed)
        np.testing.assert_array_equal(bits[:, 0], new[:, 0])
        self.assertGreater((bits[:, 1] != new[:, 1]).sum(), 0)

    def test_signed_power_and_dependent_errors(self):
        x = np.tile([1] * 4 + [-1] * 4, 2).astype(float)
        x[8:] *= -1
        x[1] *= 1.1
        x[9] *= 1.1
        s = spectral(x)
        self.assertEqual(s["role_changes_on_negation"], 8)
        self.assertEqual(s["polarity_odd_share"], 1)
        self.assertEqual(s["inverted_power_error"], 0)
        votes = [[1, -1] * 4] * 3
        d = agreement([(0, False, 1, 1, 1)] * 8, votes)
        self.assertEqual(d["wrong_unanimous"], 4)
        self.assertEqual(d["variance_ratio"], 3)
        self.assertEqual(d["independent_wrong_expected"], 1)

    def test_field_singleton_is_positive(self):
        g = np.eye(11)[None, ...]
        g[0, 0, 6] = g[0, 6, 0] = 0.75
        out = field(g, np.array([1]))
        self.assertEqual(out["lens"]["native"]["matched"]["static"], 1)
        self.assertLess(out["max_ratio_error"], 1e-12)
