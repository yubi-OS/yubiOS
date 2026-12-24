import unittest
import numpy as np
from group_math import H
from phase_math import characters, mixed, channels, power


class Spectrum(unittest.TestCase):
    def test_power_collision(self):
        # Two directed events have identical power but opposite signed readings.
        x = np.array([0.875, 0.5, 0.25, 0.375])
        y = x[[2, 3, 0, 1]]
        np.testing.assert_allclose(power(x), power(y))
        self.assertTrue((channels(x)[1:] > 0).all())
        np.testing.assert_allclose(channels(x)[1:], -channels(y)[1:])

    def test_signed_product(self):
        x = np.random.default_rng(342).normal(size=(7, 12, 4))
        np.testing.assert_allclose(characters(x) @ H.T, x, atol=1e-14)
        np.testing.assert_allclose(mixed(x), 4 * characters(x)[..., 3], atol=1e-14)
        for i in range(4):
            y = x[..., np.arange(4) ^ i]
            np.testing.assert_allclose(power(x), power(y), atol=1e-14)
            np.testing.assert_allclose(
                channels(y), channels(x) * [1, H[i, 1], H[i, 1]], atol=1e-14
            )
        self.assertEqual(channels(np.ones(4))[2], 0)
        # Same role main effect, opposite interaction, equal powers.
        a = np.array([0.0, 0.0, 1.0, 1.0]) @ H.T
        b = np.array([0.0, 0.0, 1.0, -1.0]) @ H.T
        np.testing.assert_array_equal(power(a), power(b))
        self.assertAlmostEqual(channels(a)[2], -channels(b)[2])
        self.assertGreater(channels(a)[2], 0)


if __name__ == "__main__":
    unittest.main()
