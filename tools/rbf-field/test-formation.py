"""Independent mathematical, data integrity and scoring controls for Q43."""

import unittest
from unittest.mock import patch
import numpy as np
from formation import stable, codes, S
import formation_data as d
from formation_data import ROOT, data, r
from formation_flow import jvp, advance, path, weights, window, contrast, top, truth
import formation_roles as roles
from grounded import Grounded
import condition


class Response(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(1343)
        self.R = r.unit(rng.normal(size=(13, 9)))
        self.x = r.unit(rng.normal(size=(5, 9)))
        self.v = r.unit(rng.normal(size=(5, 9)))
        self.H = np.eye(3)[np.arange(13) % 3]

    def test_growth(self):
        R = self.R
        x = self.x
        v = self.v
        w = weights(R, x, 7)
        f = lambda a: weights(R, a, 7) @ R - a
        np.testing.assert_allclose(
            jvp(R, w, v, 7), (f(x + 1e-5 * v) - f(x - 1e-5 * v)) / 2e-5, atol=1e-8
        )
        for p in w:
            lam, u = top(R, R @ R.T, p)
            B = R - p @ R
            C = B.T @ (p[:, None] * B)
            np.testing.assert_allclose(C @ u, lam * u, atol=1e-10)
            self.assertAlmostEqual(lam, np.linalg.eigvalsh(C)[-1])

    def test_signed_critical_point(self):
        R = np.array([[1.0, 0.0], [-1.0, 0.0]])
        for s in [0.5, 1.0, 2.0]:
            np.testing.assert_allclose(
                jvp(R, np.full((2, 2), 0.5), np.eye(2), s), np.diag([s - 1, -1])
            )

    def test_time_order_and_adjoint(self):
        R, x, H = self.R, self.x, self.H
        grid = np.geomspace(1, 12, 7)
        states, w = path(R, x, grid)
        a, b = np.argsort(-(w @ H), axis=1)[:, :2].T

        def run(z, g):
            for s, t in zip(g, g[1:]):
                z = z + (1 - s / t) * (weights(R, z, s) @ R - z)
            p = np.log(weights(R, z, g[-1]) @ H)
            return z, (p[np.arange(len(x)), a] - p[np.arange(len(x)), b]) / g[-1]

        eps = 1e-5
        approx = (run(x + eps * self.v, grid)[0] - run(x - eps * self.v, grid)[0]) / (
            2 * eps
        )
        np.testing.assert_allclose(advance(R, states, self.v), approx, atol=1e-7)
        norms = []
        for i in range(len(states)):
            z = run(x, grid[: i + 1])[0]
            mat = np.stack(
                [
                    (run(z + eps * u, grid[i:])[1] - run(z - eps * u, grid[i:])[1])
                    / (2 * eps)
                    for u in np.eye(R.shape[1])
                ],
                axis=1,
            )
            norms.append(np.linalg.norm(mat, axis=1))
            np.testing.assert_allclose(
                (mat * self.v).sum(1),
                (contrast(R, w, H) * advance(R, states[i:], self.v)).sum(1),
                atol=1e-7,
            )
        np.testing.assert_array_equal(window(R, states, w, H), np.argmax(norms, axis=0))

    def test_rotation(self):
        U = np.linalg.qr(np.random.default_rng(6).normal(size=(9, 9)))[0]
        p = weights(self.R, self.x, 4)
        q = weights(self.R @ U, self.x @ U, 4)
        np.testing.assert_allclose(p, q)
        np.testing.assert_allclose(
            jvp(self.R, p, self.v, 4) @ U, jvp(self.R @ U, q, self.v @ U, 4), atol=1e-12
        )

    def test_stability_and_missing_class(self):
        np.testing.assert_array_equal(
            stable(np.array([[1, 2], [2, 2], [1, 2]])), [2, 0]
        )
        self.assertEqual(codes(["a", "b"], ["c"])[1][0], -1)

    def test_traces(self):
        reports = data.read(ROOT / "formation.json")
        for name in ("schema", "fresh", "original", "reverse"):
            for method, row in reports[name].items():
                if method == "ratio":
                    continue
                for k, t in data.read(ROOT / f"trace-{name}-{method}.json").items():
                    levels = row["levels"][k]
                    p = np.empty((len(S), len(t["changes"])), int)
                    for j, changes in enumerate(t["changes"]):
                        self.assertEqual(changes[0][0], 0)
                        for i, a in changes:
                            p[i:, j] = a
                    np.testing.assert_array_equal(stable(p), t["stable"])
                    np.testing.assert_array_equal(
                        (p == t["target"]).sum(1), levels["hits"]
                    )
                    self.assertEqual(
                        sum(v >= 0 for v in t["target"]), levels["support"]
                    )

    def test_timing_join_and_uniform(self):
        for mode, panels in data.read(ROOT / "windows.json").items():
            for k, row in panels.items():
                t = np.array(row["time"])
                votes = np.array(row["every"])
                self.assertEqual(votes.shape, (24, 254))
                np.testing.assert_array_equal(
                    votes[t, np.arange(254)], row["choices"]["predicted"]
                )
                self.assertAlmostEqual(
                    (votes == truth()).sum(1).mean(),
                    data.read(ROOT / "timing.json")[mode][k]["uniform"],
                )

    def test_new_inputs(self):
        with patch.object(d, "records", side_effect=AssertionError("outcome join")):
            q, x, bank, anchors = d.load()
        self.assertEqual(d.texts(), data.read(ROOT / "fresh-receipt.json")["texts"])
        np.testing.assert_allclose(np.linalg.norm(x, axis=1), 1)
        for prompts in [q[:1], q[8:9]]:
            np.testing.assert_allclose(
                roles.markers(prompts, d.NAMES, bank),
                roles.markers(q, d.NAMES, bank)[
                    q.index(prompts[0]) : q.index(prompts[0]) + 1
                ],
            )
        self.assertEqual(len(anchors), 144)

    def test_token_collision(self):
        g = Grounded("E")
        for a, b in d.PAIRS:
            for v in r.VERBS:
                ids = lambda x, y: [
                    g.ids.get(t, 3) for t in condition.words(f"{x} {v} {y}.")
                ]
                self.assertEqual(ids(a, b), ids(b, a))
        with self.assertRaises(ValueError):
            r.bind("Dara never called Nico.", d.NAMES)

    def test_controls(self):
        rows = data.read(ROOT / "predictions.json")
        for k, sign, field in [("ambiguity", 1, "gap"), ("learned", -1, "gain")]:
            ix = np.argsort([sign * z[field] for z in rows], kind="stable")
            np.testing.assert_array_equal([rows[i][k] for i in ix], np.arange(96))
        for z in rows:
            p = z["pred"]
            for a in ("C", "D"):
                self.assertIsNone(p[a + "-erased"])
                self.assertEqual(p[a + "-restored"], p[a + "-layer2"])
                self.assertEqual(p[a + "-reversed"], p[a + "-layer2"][::-1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
