"""Signed geometry and scope controls, independent of outcome counts."""

import unittest

import numpy as np
import q61_bias
import q61_geometry
import q61_scope
from q61_evaluate import caption
from q61_panel import audit, generate, naive, syntax


class Diagnostics(unittest.TestCase):
    def test_signed_order(self):
        refs = np.eye(2, 1024)
        ordered = q61_geometry.compare_pair(refs, refs)
        swapped = q61_geometry.compare_pair(refs[::-1], refs)
        self.assertAlmostEqual(ordered["signed_cosine"], 1)
        self.assertAlmostEqual(ordered["axis"], swapped["axis"])
        self.assertAlmostEqual(ordered["margin"], -swapped["margin"])
        self.assertIsNone(q61_geometry.compare_pair(refs[[0, 0]], refs)["axis"])
        with self.assertRaises(ValueError):
            q61_geometry.compare_pair(refs, refs[[1, 1]])

    def test_signed_bias(self):
        a = q61_bias.summarize([[3, -1], [-2, 4]])
        b = q61_bias.summarize([[1, 1], [1, 1]])
        self.assertEqual(a["mean_separation"], b["mean_separation"])
        self.assertEqual((a["both"], b["both"]), (0, 2))
        self.assertEqual(a["separation_positive"], 2)

    def test_context_excludes_actual_clause(self):
        before = "They know that "
        ending = " was disputed."
        x, y = [
            q61_scope.context(
                before + s + ending, (len(before), len(before) + len(s)), True
            )
            for s in (
                "Aria did not send 4 keys to Iris",
                "3 keys were sent to Iris by Aria",
            )
        ]
        self.assertEqual(x, y)
        self.assertIn("r disputed", x)
        self.assertNotIn("l not", x)
        self.assertNotIn(
            "r disputed",
            q61_scope.context(
                before + "_" + ending, (len(before), len(before) + 1), False
            ),
        )

    def test_inventory(self):
        rows = generate()
        audit(rows)
        self.assertEqual(sum(len(r["gold"]) == 2 for r in rows), 512)
        for row in rows:
            if row["family"].startswith("dual"):
                self.assertEqual(len(naive(row["text"])), 2)
            if row["family"] == "dual_plain":
                self.assertEqual(syntax(row["text"]), row["spans"])

    def test_failed_route_is_explicit(self):
        self.assertIsNone(caption([], None))
        for ix in (None, -1, True, 9):
            with self.assertRaises(ValueError):
                caption(["caption"] * 9, ix)


class Modifier(unittest.TestCase):
    def test_augmented_offsets(self):
        from q61_modifier import _insert

        x, y = "3 coins were not sold to Tess by Milo", "Aria gave Iris 4 books"
        report = x + ", while " + y
        text, new = _insert(
            report, {(0, len(x)): True, (len(x) + 8, len(report)): False}, "recently"
        )
        self.assertEqual(
            [text[a:b] for a, b in new],
            [
                "3 coins were not recently sold to Tess by Milo",
                "Aria recently gave Iris 4 books",
            ],
        )
        self.assertEqual(list(new.values()), [True, False])

    def test_training_isolation(self):
        import q61_boundary
        from q61_modifier import TEST, TRAIN, fit, generate

        self.assertFalse(set(TRAIN) & set(TEST))
        self.assertFalse(set(TEST) & set(q61_boundary.TAG))
        self.assertEqual(len({r["text"] for r in generate()}), 128)
        base = q61_boundary.fit()
        updated = fit()
        np.testing.assert_array_equal(base["scope"], updated["scope"])
        self.assertFalse(np.array_equal(base["boundary"], updated["boundary"]))
