"""Algebra and held-out boundary checks. No network or experimental banks."""

import unittest
from pathlib import Path
import numpy as np
from scipy.linalg import expm
from group_math import (
    H,
    split,
    unit,
    rotate,
    resolution,
    field,
    propagate,
    Representation,
)
from group_attention import relative, group_scores, Reader, decode
from group_bank import sources, TRAIN, TEST


class Test(unittest.TestCase):
    def setUp(self):
        self.r = np.random.default_rng(342)
        self.x = unit(self.r.normal(size=(16, 1024)))

    def test_split(self):
        self.assertFalse({z for t in TRAIN for z in t} & {z for t in TEST for z in t})
        lines = sum(sources().values(), [])
        self.assertEqual(len(set(lines)), 480)
        self.assertEqual(len(lines), 480)

    def test_walsh(self):
        x = self.x.reshape(4, 4, -1)
        z = split(x)
        np.testing.assert_allclose(H @ z, x, atol=1e-12)
        self.assertAlmostEqual((z * z).sum(), (x * x).sum() / 4)
        for i in range(4):
            np.testing.assert_allclose(
                split(x[:, np.arange(4) ^ i]), z * H[i, :, None], atol=1e-12
            )

    def test_operator(self):
        q = unit(self.r.normal(size=(3, 8, 4, 1024)))
        m = Representation(q)
        np.testing.assert_allclose(m.parts(self.x).sum(1), self.x, atol=1e-12)
        for i in range(4):
            for j in range(4):
                np.testing.assert_allclose(
                    m.apply(m.apply(self.x, i), j), m.apply(self.x, i ^ j), atol=1e-12
                )

    def test_lens(self):
        p = self.x[0]
        x = self.x[1:]
        np.testing.assert_allclose(
            resolution(resolution(x, p, 0.32), p, -0.48),
            resolution(x, p, -0.16),
            atol=1e-12,
        )
        h = 1e-5
        np.testing.assert_allclose(
            (resolution(x, p, h) - resolution(x, p, -h)) / (2 * h),
            (x @ p)[:, None] * x - p,
            atol=2e-10,
        )

    def test_rotation(self):
        q, k = self.x[:2]
        self.assertAlmostEqual(rotate(q, 0.7) @ rotate(k, -0.5), q @ rotate(k, -1.2))
        self.assertAlmostEqual(rotate(q, 0.7) @ rotate(q, 0.7), q @ q)
        self.assertAlmostEqual(q @ rotate(k, np.pi / 2), -k @ rotate(q, np.pi / 2))

    def test_transport(self):
        a = self.x[:3, :2]
        b = np.zeros_like(a)
        np.testing.assert_allclose(
            propagate(a, b, 1.7, 0.4), rotate(a, 0.68), atol=1e-12
        )
        d = np.array([[0.8, -1.2]] * 3)
        u = propagate(propagate(a, d, 1, 0.25), d, -1, 0.25)
        v = propagate(propagate(a, d, -1, 0.25), d, 1, 0.25)
        self.assertGreater(np.linalg.norm(u - v), 1e-6)

    def test_field(self):
        x = self.x[:3]
        r = self.x[3:, :12]
        a, g = field(x[:, :12], r, 10)
        np.testing.assert_allclose(a.sum(1), 1)
        for s, w in zip(g, a):
            y = r - w @ r
            self.assertAlmostEqual(
                s, np.linalg.eigvalsh(10 * y.T @ (w[:, None] * y)).max() - 1
            )

    def test_relative(self):
        k = relative(self.r.normal(size=(3, 4)))
        z = self.r.normal(size=(8, 7, 3, 4))
        for i in range(4):
            p = np.arange(4) ^ i
            np.testing.assert_allclose(
                group_scores(z[:, :, :, p], k), group_scores(z, k)[:, :, p], atol=1e-12
            )
        self.assertTrue((decode(np.zeros((5, 2, 4)), "relative")[0] == -1).all())


if __name__ == "__main__":
    unittest.main()
