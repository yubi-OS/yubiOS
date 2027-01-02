"""Unit and negative tests using no fresh evaluation embeddings or receipts."""

import unittest

import numpy as np
from q48_model import load
from q51_model import features, slots
from q51b_data import SPLIT, N, block
from q51b_model import D, factors, fit, torch_check
from q51b_train import indices, train_axes


class BiasTest(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(5118)
        self.p = self.rng.normal(size=(80, 2, 17))
        self.x = self.rng.normal(size=(16, 17))
        self.k = self.rng.normal(size=(5, 20, 17))
        self.e = self.rng.integers(5, size=16)
        self.w = np.stack([fit(self.p), fit(self.p[::-1, ::-1].copy())])

    def test_nuisance_orthogonal(self):
        mu, w, b = self.w[0]
        d = (self.p[:, 0] - self.p[:, 1]).mean(0) / 2
        self.assertAlmostEqual(b @ d, 0)
        self.assertAlmostEqual((w - b) @ d, 1)
        self.assertAlmostEqual((w - b) @ (mu + d - mu), 1)
        self.assertAlmostEqual((w - b) @ (mu - d - mu), -1)
        # Equivalent constrained optimum via raw, centered second moment.
        x = self.p.reshape(-1, 17) - mu
        u = np.linalg.solve(x.T @ x / 2 + 0.01 * np.eye(17), d)
        np.testing.assert_allclose(w - b, u / (u @ d), atol=1e-12)

    def test_nuisance_recovery(self):
        # Both rows share the same nuisance; y encodes x-axis displacement.
        t = np.linspace(-5, 5, 40)
        center = np.column_stack([t, t])
        p = np.stack([center + [1, 0], center - [1, 0]], 1)
        mu, w, b = fit(p)
        self.assertLess(np.max(abs((center - mu) @ (w - b))), 0.001)
        self.assertGreater(np.max(abs((center - mu) @ w)), 4)
        self.assertTrue((((p - mu) @ (w - b)) * [1, -1] > 0).all())

    def test_swap_shuffle_and_singleton(self):
        x, k, e, w = self.x, self.k, self.e, self.w
        m, a = factors(x, k, e, w)
        swap = k[
            :, [2, 3, 0, 1, 8, 9, 10, 11, 4, 5, 6, 7, 16, 17, 18, 19, 12, 13, 14, 15]
        ]
        rev = self.rng.permutation(len(x))
        flip, _ = factors(x[rev], swap, e[rev], w)
        for key in m:
            np.testing.assert_allclose(flip[key], -m[key][rev])
        for i in rev:
            one, t = factors(x[[i]], k, e[[i]], w)
            self.assertAlmostEqual(m["factor"][i], one["factor"][0])
            np.testing.assert_allclose(t, a[[i]])
        self.assertLess(torch_check(x, k, e, w, m["factor"]), 1e-10)

    def test_zero_signal_and_ties(self):
        k = np.zeros_like(self.k)
        f = features(self.x, k, self.x[:2])
        for bank, w in [(k, self.w), (self.k, np.stack(2 * [fit(self.p * 0)]))]:
            m, _ = factors(self.x, bank, self.e, w)
            self.assertTrue((m["factor"] == 0).all())
            self.assertTrue((slots(f, m["factor"]) == -1).all())

    def test_training_indices(self):
        q = block(0)[-1]
        p = indices(q)
        for axis, rows in enumerate(p):
            self.assertEqual(sorted(rows.ravel()), list(range(96)))
            for j, k in rows:
                _, t, o, v, last = q[j]
                _, s, r, u, b = q[k]
                self.assertEqual((t // 2, o, (t % 2) ^ last), (s // 2, r, (s % 2) ^ b))
                self.assertEqual((v ^ last, v)[axis], 0)
                self.assertEqual((u ^ b, u)[axis], 1)
                self.assertEqual(v ^ u, axis)
        w = train_axes(self.rng.normal(size=(96, 17)), p)
        self.assertEqual(w.shape, (2, 3, 17))

    def test_manifest(self):
        manifest = load(D / "manifest.json")
        self.assertEqual((SPLIT, N), (224, 288))
        self.assertEqual(len(manifest["blocks"]), N)
        for i in range(N):
            texts, _, state, ids, y, first, _ = block(i)
            self.assertEqual(len(set(texts)), 266)
            self.assertEqual(len(y), 146)
            self.assertEqual(len({t // 2 for t in y[136:142]}), 6)
            self.assertEqual(sum(state[t // 2] == "yes" for t in ids), 6)
            self.assertEqual(manifest["blocks"][str(i)][1], first)
            self.assertEqual(y[142:], [-1] * 4)

    def test_empty_valid_resample(self):
        from q51_audit import ratio_bounds

        x = np.array([0, 1])
        self.assertEqual(ratio_bounds(x, x), [None, None])
        self.assertEqual(ratio_bounds(x + 1, 2 * x + 2), [0.5, 0.5])
