"""Q57 measurement regressions. No remote model or validation labels required."""

import json
import unittest

import numpy as np
import q57_probes as q


def example(event, x, reverse=False, unknown=False):
    actor, recipient = ("A", "B") if not reverse else ("B", "A")
    return {
        "x": np.asarray(x),
        "event": event,
        "unknown": unknown,
        "text": f"{actor} sent {recipient} three maps.",
        "gold": {
            "actor": actor,
            "recipient": recipient,
            "count": 3,
            "item": "maps",
            "negative": False,
            "verb": "send",
        },
        "order": "actor_first",
        "voice": "active",
    }


class Probes(unittest.TestCase):
    def setUp(self):
        self.a = example("shared", [1, 0, 0])
        self.b = example("shared", [0.99, 0.01, 0], reverse=True)
        self.c = example("return", [0.01, 0.99, 0])
        self.pools = [[self.a, self.b, self.c], [self.c, self.a]]

    def test_no_self_no_cross_pool_no_unresolved_positive(self):
        search = q.Search(self.pools)
        self.assertEqual(search.hits(search.native), 2)
        self.assertEqual(search.focus()["singletons"], 3)
        self.assertEqual(search.hits(search.native, 8), 2)
        bad = example("shared", [1, 0, 0], unknown=True)
        search = q.Search([[bad, self.a, self.b, self.c]])
        self.assertEqual(search.hits(search.native), 0)
        self.assertEqual(search.hits(search.native, 2), 2)
        self.assertEqual(search.focus()["unresolved"], 1)
        self.assertEqual(search.focus()["singletons"], 1)

    def test_lens_equivalence_even_at_pole(self):
        search = q.Search(self.pools)
        for scale in q.SCALES:
            sim, error = q.lens(search, np.array([-1.0, 0, 0]), scale)
            self.assertLess(error, 1e-12)
            if scale == 1:
                np.testing.assert_allclose(sim, search.native, atol=1e-12)

    def test_normalization_and_duplicate(self):
        search = q.Search(self.pools)
        table = q.allocation(search, search.native, 8, 0.5)
        self.assertEqual(table["correct_link"], 2)
        self.assertEqual(table["correct_no_link"], 3)
        self.assertGreater(table["duplicate_extra_mass"], 0)
        self.assertLess(table["adjusted_duplicate_error"], 1e-12)
        self.assertLess(table["conservation_error"], 1e-12)

    def test_no_zero_fill_for_missing_walsh_cells(self):
        s = q.Search(
            [
                [self.a, self.b],
                [self.a, {**self.b, "event": "other", "x": np.array([0.0, 1, 0])}],
            ]
        )
        block = q.spectra(s)
        self.assertEqual(block["occupied_cells"], 2)
        self.assertIsNone(block["effects"]["voice"]["signed"])
        expected = q.unit(self.b["x"])[0] / 2
        self.assertAlmostEqual(block["effects"]["identity"]["signed"], expected)
        self.assertAlmostEqual(block["effects"]["identity"]["energy"], expected**2)

    def test_full_probe_and_unseen_label_invariance(self):
        rng = np.random.default_rng(42)
        train = [
            [
                example(i // 2, rng.normal(size=3), reverse=(i % 2 == 1))
                for i in range(6)
            ]
            for _ in range(5)
        ]
        baseline = q.run(train, self.pools)
        self.assertEqual(set(baseline), {f"S{i}" for i in range(2, 12)})
        self.assertLess(len(json.dumps(baseline, allow_nan=False)), 12000)
        self.assertTrue(baseline["S6"]["eligible"])
        self.assertGreaterEqual(baseline["S7"]["mean_chord_reduction"], 0)
        test = [
            [{**row, "event": i} for i, row in enumerate(pool)] for pool in self.pools
        ]
        changed = q.run(train, test)
        self.assertNotEqual(baseline["S3"]["matched"], changed["S3"]["matched"])
        self.assertEqual(
            baseline["S4"]["selected_scale"], changed["S4"]["selected_scale"]
        )
        for key in ("gamma", "null_score", "peak_directivity", "duplicate_extra_mass"):
            self.assertEqual(
                baseline["S11"]["selected"][key], changed["S11"]["selected"][key]
            )

    def test_invalid_vectors(self):
        with self.assertRaises(ValueError):
            q.Search([[self.a, {**self.b, "x": np.zeros(3)}]])
        with self.assertRaises(ValueError):
            q.Search([[self.a]])


if __name__ == "__main__":
    unittest.main()
