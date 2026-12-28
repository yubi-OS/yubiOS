"""Synthetic checks for the reference-only prefix and plane diagnostics."""

import itertools
import tempfile
import unittest
from pathlib import Path

import numpy as np
from powers_chart import counts, focus, frame, gallery, replay, rotation


class Chart(unittest.TestCase):
    def test_prefix_gate_is_sequential(self):
        code = np.array([0, 1, 2, 3, 4, 5, 6, 7], dtype=np.uint16)
        self.assertEqual(counts(code)[:14], [1] * 14)
        self.assertEqual(focus(counts(code)), 0)
        self.assertEqual(counts(code << 13)[:4], [1, 2, 4, 8])
        self.assertEqual(focus([1, 2, 3, 4, 8]), 2)
        self.assertEqual(focus([1, 2, 4, 8]), 3)

    def test_reference_fit_ignores_queries(self):
        rng = np.random.default_rng(11)
        ref = rng.normal(size=(81, 21))
        q = rng.normal(size=(4, 21))
        a, b = frame(ref, q), frame(ref, -q)
        np.testing.assert_array_equal(a["code"][: len(ref)], b["code"][: len(ref)])
        np.testing.assert_allclose(a["plane"][: len(ref)], b["plane"][: len(ref)])
        self.assertEqual(a["variance"], b["variance"])
        for d in range(16):
            self.assertEqual(int(np.sum(a["code"][: len(ref)] >> d & 1)), 40)

    def test_radius_and_permutation(self):
        ref = np.array([0, 1, 1, 3], np.uint16) << 13
        q = np.array([0, 6, 7], np.uint16) << 13
        native = np.array([1, 2, 3])
        out = gallery(ref, q, native, 3)
        self.assertEqual(out["minimum_hamming_histogram"], [1, 1, 1])
        self.assertEqual(out["1"]["native_retained"], 2)
        for radius in [0, 1]:
            scores = []
            for indices in itertools.permutations(native):
                scores.append(
                    sum(
                        int(a ^ ref[b]).bit_count() <= radius
                        for a, b in zip(q, indices, strict=True)
                    )
                )
            self.assertAlmostEqual(
                out[str(radius)]["permuted_expected"], np.mean(scores)
            )
        self.assertEqual(gallery(ref, q, native, 0)["0"]["reference_visits"], 12)

    def test_rotation_preserves_distance(self):
        coords = np.array([[1.0, 0.0], [0.7, -0.7], [1.0, 0.0]])
        result = rotation(coords, np.array([0]))
        self.assertEqual(result["common_changes"], 0)
        self.assertEqual(result["key_only_changes"], 1)
        self.assertLess(result["max_squared_distance_error"], 1e-14)

    def test_no_truncated_replay(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            np.savez(
                p / "chart.npz", code=[1], plane=[[1, 0]], native=[0], variance=0.5
            )
            with self.assertRaises(ValueError):
                replay(p)
