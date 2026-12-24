"""Analytic controls. Run from the repository root without the vector archive."""

import unittest
import numpy as np
from numpy.testing import assert_allclose
from entropy_math import (
    chain,
    gaussian,
    partition,
    processing,
    rate_distortion,
    renyi,
    thermal,
)


class InformationTests(unittest.TestCase):
    def test_chain(self):
        p = np.zeros((2, 3, 2, 2))
        p[0, 0, :, :] = 0.25
        p[1, :, 0, 0] = 1 / 3
        assert_allclose(chain(p), [[0, 1, 1, 2], [np.log2(3), 0, 0, np.log2(3)]])
        rng = np.random.default_rng(342)
        p = rng.dirichlet(np.ones(24), 10).reshape(-1, 6, 2, 2)
        a = chain(p)
        assert_allclose(a[:, :3].sum(1), a[:, 3])
        assert_allclose(
            a[:, 2], (p.sum(3) * renyi(p / p.sum(3, keepdims=True))).sum((1, 2))
        )

    def test_renyi(self):
        for order in (0, 0.5, 1, 2, np.inf):
            assert_allclose(renyi([[1, 0, 0], [0.5, 0, 0.5]], order), [0, 1])
        p = np.array([0.15, 0.25, 0.6])
        assert_allclose(2 ** renyi(p, 2), 1 / (p @ p))
        self.assertGreater(renyi(p), renyi(p, 2))

    def test_heat(self):
        s = np.array([[1.0, 2, 4], [7, 7, 7]])
        b = 1.2
        p, c = thermal(s, b)
        assert_allclose(thermal(s + 10, b)[1], c)
        self.assertEqual(c[1], 0)
        d = 1e-5
        derivative = ((thermal(s, b + d)[0] - thermal(s, b - d)[0]) * s).sum(1) / (
            2 * d
        )
        assert_allclose(c, b * b * derivative, atol=1e-9)
        assert_allclose(thermal(s, 0)[0], 1 / 3)
        self.assertTrue(np.isfinite(thermal(s, 1e5)[0]).all())

    def test_gaussian(self):
        r = np.array([[-1, -0.4, 0.4, 1], [1, 1, 1, 1], [1, -1, 1, -1]])
        assert_allclose(gaussian(r, 0)[:, :2], 0, atol=1e-12)
        d = 1e-4
        a = gaussian(r, 1)
        assert_allclose(
            (gaussian(r, 1 + d) - gaussian(r, 1 - d))[:, :2] / (2 * d),
            a[:, 2:] / 2,
            atol=1e-8,
        )
        assert_allclose(a[1], 0, atol=1e-12)
        assert_allclose(a[2, [1, 3]], 0, atol=1e-12)
        self.assertGreater(a[0, 2], a[0, 3])

    def test_processing(self):
        y = np.arange(8)
        assert_allclose(processing(y, y, y ^ 1, y // 2, np.zeros(8)), [3, 3, 2, 0])
        with self.assertRaises(ValueError):
            processing(y, y // 2, y)
        with self.assertRaises(ValueError):
            processing(y, y % 2, y // 4)

    def test_bottleneck(self):
        x = np.arange(16)
        y = x // 2
        a, b, c = [partition(y, x % 2, z) for z in (x, y, y // 2)]
        self.assertEqual(a["voiceLeak"], 1)
        self.assertEqual(b["voiceLeak"], 0)
        self.assertEqual(b["semantic"], a["semantic"])
        self.assertLess(b["objective"], min(a["objective"], c["objective"]))
        self.assertEqual(c["direction"], 1)

    def test_distortion(self):
        for slope in (0, 1, 3, 10):
            r = rate_distortion([0.5, 0.5], [[0, 1], [1, 0]], slope)
            d = 1 / (1 + 2**slope)
            assert_allclose([r["bits"], r["distortion"]], [1 - renyi([d, 1 - d]), d])
        self.assertAlmostEqual(
            rate_distortion([0.9, 0.1], [[0, 1], [1, 0]], 1)["distortion"], 0.1
        )

    def test_invalid(self):
        for bad in ([1, 1], [1.1, -0.1], [np.nan], []):
            with self.assertRaises(ValueError):
                renyi(bad)
        for func, args in [
            (chain, (np.ones((1, 2, 2)),)),
            (thermal, ([[1]], -1)),
            (gaussian, ([[1] * 4], -1)),
            (rate_distortion, ([1], [[np.inf]], 0)),
        ]:
            with self.assertRaises(ValueError):
                func(*args)


if __name__ == "__main__":
    unittest.main()
