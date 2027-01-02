"""Analytic cases, independent direct steps and locked public fixtures."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
from nexus_controls import residuals
from nexus_direct import evaluate
from nexus_field import BOTH, COPIES, ORIGINAL, PAIR, lens, path, read, scale, sign
from nexus_replay import DEFAULT, rebuild


class NexusGeometry(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(900)
        x = rng.normal(size=(8, 16, 26))
        self.x = x / np.linalg.norm(x, axis=2, keepdims=True)
        self.g = self.x @ self.x.transpose(0, 2, 1)

    def test_lens_against_sphere_map(self):
        x = self.x[:, :-1]
        pole = self.x[:, -1:, :]
        h = np.sum(x * pole, axis=2, keepdims=True)
        for a in (0.5, 1, 2, 4):
            u = a * (x - h * pole) / (1 + h)
            r = np.sum(u * u, axis=2, keepdims=True)
            y = (2 * u + (1 - r) * pole) / (1 + r)
            np.testing.assert_allclose(
                lens(self.g, a), y @ y.transpose(0, 2, 1), atol=3e-14, rtol=0
            )
        with self.assertRaises(ValueError):
            lens(self.g, 0)
        with self.assertRaises(ValueError):
            scale(np.ones_like(self.g))

    def test_poles_and_nonmonotonicity(self):
        x = np.array([[0.6, 0.8], [0.6, -0.8], [-1, 0], [1, 0], [1, 0]])
        g = (x @ x.T)[None, :, :]
        self.assertAlmostEqual(lens(g, 2)[0, 0, 1], -1)
        self.assertGreater(lens(g, 4)[0, 0, 1], lens(g, 2)[0, 0, 1])
        self.assertAlmostEqual(lens(g, 4)[0, 2, 3], -1)

    def test_projection_preserves_all_source_and_singleton_scores(self):
        for align in (True, False):
            g = residuals(self.g, align)
            np.testing.assert_array_equal(self.g[:, [0, 6], :10], g[:, [0, 6]])
            np.testing.assert_allclose(path(g)["raw"], path(self.g)["raw"])
        bad = self.g.copy()
        bad[:, 6, 0] = 1
        with self.assertRaises(ValueError):
            residuals(bad, False)

    def test_exact_pair_and_duplicate_mass(self):
        for steps in (7, 28):
            pair = path(self.g, PAIR, steps=steps)
            copies = path(self.g, COPIES, steps=steps)
            np.testing.assert_array_equal(pair["sign"], sign(pair["initial"]))
            np.testing.assert_allclose(
                pair["probs"], copies["probs"], atol=2e-13, rtol=0
            )
        tie = path(np.ones_like(self.g), PAIR)
        self.assertFalse(tie["sign"].any())
        with self.assertRaises(ValueError):
            path(self.g, ([], [1]))

    def test_finite_steps(self):
        for split in (ORIGINAL, BOTH, PAIR):
            result = path(self.g, split)
            self.assertTrue((result["growth"] >= -1e-12).all())
            self.assertLess(result["odds_error"], 1e-10)
            self.assertLess(result["identity_error"], 1e-10)
            np.testing.assert_allclose(
                result["velocity"] * 127, result["changes"].sum(1), atol=1e-12
            )
        for balance in (True, False):
            r = path(self.g, balanced=balance)
            for i, x in enumerate(self.x):
                values = evaluate(x[0], x[ORIGINAL[0] + ORIGINAL[1]], balance, 7)
                self.assertEqual(values[0], r["sign"][i])
                self.assertAlmostEqual(values[1], r["p"][i], places=11)

    def test_public_cosines_and_reversal(self):
        g = read(DEFAULT)
        self.assertEqual(g.shape, (352, 16, 16))
        for steps in (7, 28):
            self.assertTrue((path(g, balanced=False, steps=steps)["sign"] == -1).all())
            self.assertTrue((path(g, steps=steps)["sign"] == 1).all())
        rows = rebuild(DEFAULT)
        self.assertEqual(sum(r["truth"] == r["q56"] for r in rows), 314)

    def test_reject_corruption(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for f in ("capture.json", "geometry.npz", "observations.json"):
                shutil.copyfile(DEFAULT / f, folder / f)
            observations = json.loads((folder / "observations.json").read_text())
            observations[0]["offset"] += 1
            (folder / "observations.json").write_text(json.dumps(observations))
            with self.assertRaisesRegex(ValueError, "changed capture"):
                read(folder)
