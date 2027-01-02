"""Exercise the real-corpus acceptance decision without fitting a corpus."""
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "papers/scripts"))
import gapD_selection_gate as gate


def panel(real=6.0, control=5.0):
    return [
        dict(target=i, best_J=3.0 + (control if i else real), identity_J=3.0,
             evaluations=471, guard_rejections=40)
        for i in range(21)
    ]


class SelectionTests(unittest.TestCase):
    def test_unique_winner(self):
        result = gate.adjudicate(panel())
        self.assertTrue(result["accepted"])
        self.assertEqual(result["rank_p"], 1 / 21)
        self.assertEqual(result["controls_over_2"], 20)

    def test_real_must_clear_original_floor(self):
        self.assertFalse(gate.adjudicate(panel(real=2, control=1))["accepted"])

    def test_stronger_or_tied_control_blocks_even_large_gain(self):
        for control in (6, 25):
            rows = panel()
            rows[-1]["best_J"] = rows[-1]["identity_J"] + control
            result = gate.adjudicate(rows)
            self.assertFalse(result["accepted"])
            self.assertEqual(result["rank_p"], 2 / 21)

    def test_complete_panel_required(self):
        rows = panel()
        for malformed in (rows[:11], rows[:-1], rows[:-1] + [rows[1]], rows[1:] + rows[:1]):
            with self.assertRaises(ValueError):
                gate.adjudicate(malformed)

    def test_invalid_control_is_never_dropped(self):
        for field, value in (("best_J", math.nan), ("identity_J", math.inf),
                             ("evaluations", 470), ("guard_rejections", 471),
                             ("best_J", 1)):
            rows = panel()
            rows[11][field] = value
            with self.assertRaises(ValueError):
                gate.adjudicate(rows)

    def test_condition_on_one_center(self):
        matrix = np.eye(3)
        center = matrix[::-1].copy()
        with (
            patch.object(gate.dfc, "curveball", return_value=center) as draw,
            patch.object(gate.dfc, "matrix_to_sphere", side_effect=lambda m: m),
        ):
            gate.panel(matrix)
        self.assertEqual(draw.call_count, 21)
        self.assertIs(draw.call_args_list[0].args[0], matrix)
        for call in draw.call_args_list[1:]:
            self.assertIs(call.args[0], center)
            self.assertEqual(call.args[1], draw.call_args_list[0].args[1])

    def test_margin_drift(self):
        with patch.object(gate.dfc, "curveball", return_value=np.zeros((3, 3))):
            with self.assertRaisesRegex(ValueError, "margin"):
                gate.panel(np.eye(3))

    def test_nonqualifying_result_fails_the_command(self):
        with (
            patch.object(gate.dfc, "load_real_corpus_matrix", return_value=np.zeros((2286, 9))),
            patch.object(gate, "panel", return_value=[]),
            patch.object(gate, "ProcessPoolExecutor") as workers,
            patch("builtins.print"),
        ):
            workers.return_value.__enter__.return_value.map.return_value = panel(real=4)
            with self.assertRaisesRegex(SystemExit, "failed the selection"):
                gate.main()

    def test_equal_search_pressure(self):
        seen = []

        def fit(obj, rng, **budget):
            seen.append((obj.datasets, rng.normal(), budget))
            stats = {"guard_pass": True, "null_sd": 1.0}
            return None, 10, stats, 2, stats

        pool = [(2, "b"), (0, "real"), (1, "a")]
        with patch.object(gate.gap, "optimize", side_effect=fit):
            gate.score(0, pool=pool)
            gate.score(1, pool=pool)
        self.assertEqual(seen[0][0], ["real", "b", "a"])
        self.assertEqual(seen[1][0], ["a", "b", "real"])
        self.assertEqual(seen[0][1:], seen[1][1:])

    def test_guard_and_null_spread(self):
        for guard, sd in ((False, 1.0), (True, 0.0), (True, math.inf)):
            stats = {"guard_pass": guard, "null_sd": sd}
            with patch.object(gate.gap, "optimize", return_value=(None, 4, stats, 1, stats)):
                with self.assertRaises(ValueError):
                    gate.score(0, pool=[(0, "real")])


if __name__ == "__main__":
    unittest.main()
