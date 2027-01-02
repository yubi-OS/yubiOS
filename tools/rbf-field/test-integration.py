"""Offline mathematical and I/O regression checks for PR 342."""

import hashlib, lzma, subprocess, sys, tempfile, unittest
from pathlib import Path
import numpy as np
from scipy.special import softmax
import torch
import vector_codec as codec
from transport import log_reference_prior, protect, Field
from integration_data import c, unit, chart, get
from subword_bridge import tangent, improve, protected, Bridge
from ontology_open import ancestors, deregister, quantile
from evidence_policy import coupled, ejs, threshold, Model, schedule
from critical_modes import control, modes, first, second, jac
from replay_assets import verify


class Integration(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(20261223)
        self.a = unit(self.rng.normal(size=(32, 16))).astype("<f4")

    def test_sparse_loss_and_checkpoint(self):
        from fit_state import compact_loss, snapshot, restart
        import torch.nn.functional as F

        targets = torch.tensor([[2, 1, 0, 0], [2, 2, 1, 0]])
        weights = torch.tensor([1.0, 1.0, 2.0])
        valid = targets.ne(0)
        x = torch.randn(2, 4, 3, requires_grad=True)
        dense = F.cross_entropy(
            x.flatten(0, 1), targets.flatten(), weight=weights, ignore_index=0
        )
        probs = (x.softmax(-1) * valid[..., None]).sum(1) / valid.sum(1, keepdim=True)
        ce, bag = compact_loss(x[valid], targets, weights)
        torch.testing.assert_close(ce, dense)
        torch.testing.assert_close(bag, probs)
        g = torch.autograd.grad(dense + probs.square().sum(), x)[0]
        torch.testing.assert_close(
            g, torch.autograd.grad(ce + bag.square().sum(), x)[0]
        )
        model = torch.nn.Linear(2, 3)
        opt = torch.optim.AdamW(model.parameters())
        model(torch.ones(1, 2)).sum().backward()
        opt.step()
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "demo.state"
            snapshot(path, 5, model, opt)
            v = torch.rand(4)
            w = model.weight.detach().clone()
            model.reset_parameters()
            self.assertEqual(restart(path, model, opt), 5)
            torch.testing.assert_close(torch.rand(4), v)
            torch.testing.assert_close(model.weight, w)

    def test_path_gain(self):
        from accumulated import travel, finite, ordered

        R = self.a[:8].astype(float)
        Q = np.linalg.qr((R[1:] - R[0]).T, mode="reduced")[0]
        s = 2.0 ** np.arange(-1, 4, 0.5)
        path, info = finite(
            R, self.a[-1].astype(float), s, Q, unit(self.rng.normal(size=16))
        )
        _, T, _ = travel(R, self.a[-1].astype(float), s, np.eye(16))
        spectrum = np.r_[
            info["gains"], np.full(info["multiplicity"], info["orthogonalGain"])
        ]
        np.testing.assert_allclose(
            np.sort(spectrum), np.linalg.svd(T, compute_uv=False)[::-1]
        )
        self.assertLessEqual(ordered(path, self.rng)["integerLow"], 1)

    def test_packet(self):
        from verified_packet import packet, read
        from grounded import fingerprint

        x = np.arange(1024, dtype="<f4")
        e = dict(
            vector_sha256=fingerprint(x),
            source="device",
            identifier="Unit_97",
            value=101,
        )
        p = packet(x, e)
        z, meta, s = read(p)
        self.assertEqual(z.tobytes(), x.tobytes())
        self.assertEqual(meta, e)
        self.assertEqual(s, "Unit_97 = 101")
        self.assertIsNone(read(packet(x))[2])
        with self.assertRaises(ValueError):
            read(p[:-1])
        with self.assertRaises(ValueError):
            packet(x[::-1], e)
        with self.assertRaises(ValueError):
            packet(x, dict(e, actor="A"))
        with self.assertRaises(ValueError):
            packet(x, dict(e, value=True))

    def test_prior(self):
        H = np.eye(2)[[0, 1, 1]]
        np.testing.assert_allclose(softmax(log_reference_prior(H)) @ H, [0.5, 0.5])
        np.testing.assert_allclose(
            softmax(log_reference_prior(H, [0.3, 0.7])) @ H, [0.3, 0.7]
        )
        np.testing.assert_allclose(
            softmax(log_reference_prior(H, "empirical")) @ H, [1 / 3, 2 / 3]
        )
        for bad in (np.eye(3)[:2], H * 0, H + 0.5):
            with self.assertRaises(ValueError):
                log_reference_prior(bad)

    def test_ambient(self):
        f = Field(c.Frame())
        x = f.R[:3]
        w, p = f.weights(x)
        k = np.exp(f.s * (f.T(x) @ f.Y.T - 1)) @ f.H / f.H.sum(0)
        np.testing.assert_allclose(p, k / k.sum(1, keepdims=True))
        np.testing.assert_allclose(w.sum(1), 1)
        np.testing.assert_allclose(
            protect(np.array([4.0, 4.0]), np.ones(2), np.array([0.0, 1.0]), 0.125),
            [4.0, 1.375],
        )

    def test_float_bits(self):
        a = np.arange(40, dtype="<u4").reshape(4, 10)
        a[0, :4] = [0x80000000, 0x7FC01234, 0xFF800000, 0x7F800000]
        encoded = codec.encode(a.view("<f4"))
        self.assertEqual(codec.decode(encoded).tobytes(), a.tobytes())
        for bad in (
            encoded[:-1],
            encoded + b"a",
            encoded[:12],
            encoded[:22] + b"abc" + encoded[25:],
        ):
            with self.assertRaises((ValueError, lzma.LZMAError, KeyError)):
                codec.decode(bad)

    def test_grid(self):
        fit = codec.fit(self.a, np.arange(len(self.a)) % 2)
        p = codec.encode(self.a, "grid", fit)
        np.testing.assert_array_equal(
            codec.decode(p, fit) * 65536, codec.grid(self.a, 16)
        )
        with self.assertRaises(ValueError):
            codec.decode(p, dict(fit, dc=0))
        self.assertTrue(np.all(codec.steps(fit, 32) <= codec.steps(fit, 1)))
        z = codec.grid(self.a, 16)
        np.testing.assert_array_equal(codec.walsh(codec.walsh(z), True), z)

    def test_portable(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            self.a.tofile(tmp / "src")
            path = Path(codec.__file__).resolve()
            (tmp / "labels").write_text("a\nb\n" * 16)

            def run(*args):
                subprocess.run([sys.executable, path, *args], cwd=tmp, check=True)

            run("fit", "src", "model", "--labels", "labels", "--width", "16")
            run(
                "encode",
                "src",
                "coded",
                "--model",
                "model",
                "--mode",
                "grid",
                "--width",
                "16",
            )
            run("decode", "coded", "back", "--model", "model")
            np.testing.assert_array_equal(
                np.fromfile(tmp / "back", "<f4").reshape(self.a.shape) * 65536,
                codec.grid(self.a, 16),
            )

    def test_roles(self):
        x, y = self.a[:2].astype(float)
        np.testing.assert_allclose(tangent(x, unit(y)) @ unit(y), 0, atol=1e-12)
        best = ("a", y, -1.0, 1.0)
        self.assertEqual(improve(best, ["b"], x, lambda _: [x], lambda _: 0.0)[0], "a")
        self.assertEqual(improve(best, ["b"], x, lambda _: [x], lambda _: 1.0)[0], "b")
        self.assertEqual(protected("ok", ["ID-007", "101"]), "ID-007 101 ok")
        b = Bridge([4], 32)
        self.assertEqual(
            b([torch.zeros(2, k) for k in [4, 1024, 1024, 1024]]).shape, (2, 8, 32)
        )

    def test_modes(self):
        r = control()
        self.assertTrue(r["unequal32"]["finiteMode"])
        self.assertFalse(r["equal32"]["finiteMode"])
        self.assertFalse(r["unequal4"]["finiteMode"])
        a, l = modes(np.eye(8))
        np.testing.assert_allclose(a, 1)
        self.assertAlmostEqual(l, 0)

    def test_decoder_jacobian(self):
        m = c.Reader(c.ARCHIVE, "D")
        x = m.frame.x[:1]
        h, mem = first(m, x)
        with torch.no_grad():
            expected = m.model(
                m.frame.encode(x, True), torch.ones((1, 1), dtype=torch.long), tail=True
            )[0]
            torch.testing.assert_close(
                m.model.head(second(m.model, h, mem)), expected, rtol=1e-4, atol=1e-4
            )
            J = jac(m.model, h, mem)
            z = unit(self.rng.normal(size=192))
            delta = torch.tensor(z.reshape(1, 4, 48), dtype=torch.float32) * 0.01
            a, b = h.clone(), h.clone()
            a[:, 1:] += delta
            b[:, 1:] -= delta
            fd = (
                ((second(m.model, a, mem) - second(m.model, b, mem)) / 0.02)
                .numpy()
                .flatten()
            )
            self.assertLess(np.linalg.norm(fd - J @ z) / np.linalg.norm(fd), 0.03)

    def test_ledger(self):
        n = 32
        codes = np.array([str(i % 4 + 10) + str(100 + i % 8) for i in range(n)])
        train = self.rng.integers(2, size=(n, 10))
        m = Model(self.a.astype(float), codes, train)
        purchases = set()

        def ask(i, j):
            self.assertNotIn((i, j), purchases)
            purchases.add((i, j))
            return 1

        s, trace = schedule(m, self.a[:8], ask, 12)
        self.assertEqual(len(trace), 12)
        self.assertEqual(len(purchases), len(trace))
        self.assertTrue(all(z.final(np.inf) == z.initial for z in s))
        for i, _, _, verify_last in trace:
            if verify_last:
                self.assertTrue(s[i].done)

    def test_coupling(self):
        p = np.array([0.2, 0.3, 0.5])
        f = np.log(p)
        np.testing.assert_allclose(coupled(f[:, None] - f, np.ones((3, 3))), p)
        g = ejs(p, np.array([[0.1, 0.5], [0.1, 0.5], [0.2, 0.5]]))
        self.assertGreater(g[0], 0)
        self.assertAlmostEqual(g[1], 0)
        self.assertTrue(np.isinf(threshold([(1, 0.5, False)])))
        self.assertEqual(threshold([(i, 0.4, i == 2) for i in range(20)]), 0.4)

    def test_dag(self):
        chain = ancestors(dict(A=["B", "C"], B=["D"], C=["D"]))
        self.assertEqual(chain("A"), {"A", "B", "C", "D"})
        for method in (False, True):
            np.testing.assert_allclose(
                np.linalg.norm(
                    chart(self.a.astype(float), np.arange(20), method), axis=1
                ),
                1,
            )
        self.assertEqual(quantile([1, 2, 3], 0.25), 3)
        with self.assertRaises(ValueError):
            verify(b"xyz", hashlib.sha256(b"abc").hexdigest())


if __name__ == "__main__":
    unittest.main(verbosity=2)
