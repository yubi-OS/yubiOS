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


class ReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from phase_reader import PhaseReader
        from group_math import unit

        rng = np.random.default_rng(3420)
        t = unit(rng.normal(size=(3, 5, 4, 1024)))
        cls.x = t[1, 0]
        cls.b = t[0]
        cls.m = PhaseReader(t, True)

    def test_radius(self):
        from phase_reader import reciprocal

        p = self.m.pole
        x = np.vstack([self.x, p, -p])
        for Q in (1.0, 0.3, 7.0):
            y = reciprocal(x, p, Q)
            np.testing.assert_allclose(np.linalg.norm(y, axis=1), 1, atol=1e-12)
            np.testing.assert_allclose(reciprocal(y, p, Q), x, atol=1e-12)

            def radius(z):
                h = z[:4] @ p
                return np.sqrt((1 - h) / (1 + h))

            np.testing.assert_allclose(radius(x) * radius(y) * Q, 1)
        with self.assertRaises(ValueError):
            reciprocal(x, p, 0)

    def test_tensor(self):
        from phase_reader import features

        a = features(self.x, self.b, self.m.pole, self.m.Q)
        s = (self.x @ self.b.reshape(-1, 1024).T).reshape(4, -1, 4)
        for i in range(3):
            np.testing.assert_allclose(a[:, :, 0, i], channels(s ** (2**i)), atol=1e-12)

    def test_reader(self):
        from phase_reader import MODES
        from group_attention import decode

        for mode in MODES:
            f = lambda x, b: self.m.logits(x, b, mode)
            z = f(self.x, self.b)
            np.testing.assert_allclose(f(self.x[:1], self.b), z[:1], atol=1e-10)
            np.testing.assert_allclose(f(self.x, self.b[::-1]), z[:, ::-1], atol=1e-10)
            for i in (1, 2, 3):
                b = self.b.copy()
                idx = np.arange(4) ^ i
                b[1] = b[1, idx]
                expect = z.copy()
                expect[:, 1] = z[:, 1, idx]
                np.testing.assert_allclose(f(self.x, b), expect, atol=1e-10)
        self.assertTrue((decode(z, "power")[0] == -1).all())
        with self.assertRaises(ValueError):
            self.m.logits(self.x * 0, self.b)

    def test_gate(self):
        from read_semantics import result
        from group_attention import read
        from group_bank import TEST
        from grounded import fingerprint
        from vector_codec import encode

        raw = self.x[0].astype("<f4")
        call = lambda x: read(self.m, x[None], self.b, TEST[:5], "phase")
        for packet in [raw.tobytes(), encode(raw[None])]:
            out = result(packet, experimental=call)
            self.assertTrue(out["abstained"])
            self.assertFalse(out["unverified_candidates"][0]["verified"])
        side = dict(
            source="unit",
            vector_sha256=fingerprint(raw),
            claims=[
                dict(actor="A", patient="B", verb="called", event="e", negative=False)
            ],
        )
        trusted = result(
            raw.tobytes(), side, lambda x: self.fail("unexpected proposal")
        )
        self.assertIn("A called B", trusted["statement"])
        with self.assertRaises(ValueError):
            result((-raw).tobytes(), side, call)


if __name__ == "__main__":
    unittest.main()
