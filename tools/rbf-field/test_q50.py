import unittest

import numpy as np
from q50_data import N, block
from q50_model import H4, H, make, margins, unit


class Checks(unittest.TestCase):
    def test_symmetry(self):
        for h in (H, H4):
            self.assertEqual(
                sum(np.array_equal(a * b, h[0]) for i, a in enumerate(h) for b in h[i + 1 :]),
                (len(h) - 1) // 2,
            )
            np.testing.assert_array_equal(h @ h.T, np.eye(len(h)) * h.shape[1])

    def test_single_and_zero(self):
        g = H[0][:, None][None]
        for x in (np.ones((1, 1)), np.zeros((1, 1))):
            s, _, d, uv, share, _ = margins(x, g)
            self.assertEqual(s[0, 0], x.item())
            for a in (d, uv, share):
                self.assertTrue((a == 0).all())

    def test_circles(self):
        rng = np.random.default_rng(52)
        x, k = rng.normal(size=(9, 16)), rng.normal(size=(9, 8, 16))
        s, raw, d, uv, share, _ = margins(x, k)
        np.testing.assert_allclose((uv * uv).sum(-1), 1.0)
        np.testing.assert_allclose(share * uv[:, :, 1], d)
        np.testing.assert_allclose(raw.sum(1) / (s * s).sum(1), d.sum(1))
        np.testing.assert_allclose(margins(2 * x, 2 * k)[2], d)

    def test_blind(self):
        rng = np.random.default_rng(53)
        x, k, r = [
            unit(rng.normal(size=shape)) for shape in [(8, 24), (4, 2, 2, 24), (4, 2, 8, 24)]
        ]
        ev, f, b, _ = make(x, k, r)
        e, g, a, _ = make(x, k[::-1, ::-1], np.roll(r[::-1], 4, axis=2))
        np.testing.assert_array_equal(ev, 3 - e)
        for key in f:
            if key not in ("free", "selector"):
                np.testing.assert_allclose(f[key], -g[key], atol=1e-12)
        for key in b:
            np.testing.assert_allclose(b[key], -a[key], atol=1e-12)
        np.testing.assert_allclose(make(x[:1], k, r)[1]["gated"], f["gated"][:1], atol=1e-12)

    def test_frames(self):
        for i in range(N):
            lines, events, states, ids = block(i)
            self.assertEqual(len(lines), 390)
            for j, t in enumerate(ids):
                a, v, b = events[t]
                self.assertNotEqual(states[t // 2], "missing")
                for start in (120 + t * 8, 220 + j * 8, 300 + j * 8):
                    for z, line in enumerate(lines[start : start + 8]):
                        self.assertEqual(line.index(a) > line.index(b), bool(z % 2))
                        self.assertIn(v, line)
                self.assertEqual(lines[380 + j], f"Report — {b} was {v} by {a}.")


class DeliveryAndParity(unittest.TestCase):
    def test_permutation_and_independent_tensor(self):
        from q48_torch import tensor
        from q50_freeze import blind
        from q50_verify import compute

        rng = np.random.default_rng(906)
        x, k, r = [
            unit(rng.normal(size=shape)) for shape in ((20, 1024), (5, 2, 2, 1024), (5, 2, 8, 1024))
        ]
        event, m, _ = blind(x, k, r, 803)
        e, w = compute(tensor(x), tensor(k), tensor(r))
        np.testing.assert_array_equal(event, e.numpy())
        for key, t in w.items():
            np.testing.assert_allclose(t.numpy(), m[key], rtol=0, atol=1e-9)

    def test_individual_pairs(self):
        from q50_model import margins

        for i in range(3):
            a, b = H[2 * i + 1 : 2 * i + 3]
            for flip in (-1, 1):
                k = (a + flip * b)[None, :, None]
                _, raw, d, uv, share, _ = margins(np.ones((1, 1)), k)
                self.assertEqual(d[0, i], flip)
                self.assertEqual(share[0, i], 1)
                self.assertEqual(raw[0, i], 2 * flip)
                self.assertEqual(uv[0, i, 1], flip)
                self.assertEqual(np.count_nonzero(d), 1)

    def test_denominator(self):
        from q49_audit import classify

        for j, p in enumerate(([0, 1], [0, 0], [1, 0], [2, 3], [-2, 1], [-1, 0])):
            votes = np.arange(10)
            votes[:2] = p
            kind, _ = classify(votes)
            self.assertEqual(kind[0, 0], j)

    def test_nonassertions(self):
        from q45_freeze import Source
        from q48_freeze import records

        _, events, states, ids = block(0)
        rng = np.random.default_rng(50)
        src = Source(rng.normal(size=(100, 1024)).astype("f"), records(events, states), events)
        for j in range(96, 100):
            for key in ids:
                self.assertNotEqual(src.ask(j, int(key)), "yes")
        self.assertFalse(src.sent)
        src.ask.cache_clear()
