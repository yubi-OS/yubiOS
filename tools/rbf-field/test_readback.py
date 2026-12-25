import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
from coverage_freeze import balanced
from q48_data import save
from readback_audit import analyze, losses, mask, orientation, pools
from readback_data import PAIRS, N, block
from readback_freeze import scores, select


class Readback(unittest.TestCase):
    def test_frames(self):
        for i in range(N):
            texts, events, states, ids, y = block(i)
            self.assertEqual(len(set(texts)), 280)
            self.assertTrue(np.all((ids[::2] ^ 1) == ids[1::2]))
            self.assertEqual(sum(states[t // 2] == "yes" for t in ids), 6)
            for j, t in enumerate(ids):
                a, v, b = events[t]
                self.assertEqual(texts[200 + j], f"Report — {b} was {v} by {a}.")
                self.assertEqual(texts[210 + j], f"Report — {a} {v} {b}.")
                self.assertEqual(
                    texts[220 + j], f"Report — {a} {v} {b}. In other words, {b} was {v} by {a}."
                )
                self.assertEqual(texts[231 + 2 * j], f"{b} was {v} by {a}")
                self.assertEqual(texts[251 + 2 * j], f"Report — {b} was {PAIRS[i][1]} by {a}.")
            for j, t in enumerate(y[:96]):
                a, v, b = events[t]
                s = texts[100 + j]
                actor, patient = (
                    ("former", "latter") if s.index(a) < s.index(b) else ("latter", "former")
                )
                self.assertTrue(
                    s.endswith(
                        (
                            f"the {actor} {v} the {patient}.",
                            f"the {patient} was {v} by the {actor}.",
                        )
                    )
                )

    def test_sparsity(self):
        y = block(7)[-1]
        for tag, z in pools(y, 7):
            for idx in z:
                self.assertEqual(len(set(idx)), len(idx))
                self.assertEqual(sum(y[idx] < 0), 4)
                active, counts = np.unique(y[idx[:-4]], return_counts=True)
                self.assertTrue(np.all(counts == int(tag[-1])))
                self.assertEqual(len(active), 12 if tag.startswith("both") else 6)
                self.assertEqual(len(set(active // 2)), 6)

    def test_disjoint_losses(self):
        counts = mask(
            np.arange(6)[None], np.array([[0, 0, 1, 2, 3, 4]]), np.array([0, 0, 1, 2, 3, -1])
        )[0]
        p = np.arange(10)
        p[0], p[1], p[2] = 1, 4, -1
        z = losses(np.arange(10) < 6, counts, p)
        self.assertEqual(
            [
                z[k]
                for k in ("verified", "before", "after", "correct", "reversed", "wrongEvent", "tie")
            ],
            [4, 2, 3, 1, 1, 1, 1],
        )
        self.assertEqual(z["readable"], 3)

    def test_single_message(self):
        rng = np.random.default_rng(228)

        def unit(n):
            a = rng.normal(size=(n, 1024))
            return a / np.linalg.norm(a, axis=1, keepdims=True)

        ref = SimpleNamespace(pole=unit(1)[0], Q=2.0)
        x = unit(5)
        args = (unit(20).reshape(10, 2, -1), unit(20), unit(20), unit(10))
        allrows = scores(ref, x, *args)
        for j in range(5):
            for key, v in scores(ref, x[j : j + 1], *args).items():
                np.testing.assert_allclose(v[0], allrows[key][j], atol=1e-12)
        self.assertEqual(select(np.ones((1, 10)))[0], -1)

    def test_bias_and_swaps(self):
        g = np.zeros((10, 10, 2))
        g[np.arange(10), np.arange(10), 1] = 0.3
        g[1, 0, 0] = 0.4
        g[[2, 3], [3, 2], 1] = 0.5
        z = orientation(
            {"cosines": g, "returns": {"nearest": select(g.max(2)), "passive": select(g[:, :, 1])}},
            np.arange(10) < 6,
        )
        for key in (
            "collapse",
            "fullSwap",
            "complete",
            "localBias",
            "localSwap",
            "localBoth",
            "passiveRepairs",
        ):
            self.assertEqual(z[key], 1)

    def test_synthetic_receipts(self):
        with TemporaryDirectory() as f:
            root = Path(f)
            texts, _events, _states, ids, y = block(0)
            save(root / "0.json", texts)
            rng = np.random.default_rng(766)
            rng.normal(size=(280, 1024)).astype("<f4").tofile(root / "0.f32")
            slots = np.array([list(ids).index(t) if t in ids else 0 for t in y])
            order = np.arange(100)
            entry = {
                "cosines": np.zeros((10, 10, 2)),
                "returns": {"nearest": order[:10], "passive": order[:10]},
                "plan": {
                    "slots": {"native": slots, "nearest": slots},
                    "order": {"value": order, "balancedNearest": balanced(order, slots)},
                },
            }
            a, logs = analyze(root, 0, entry)
            self.assertEqual(a["full"]["balanced"]["correct"], 6)
            self.assertEqual(len(logs["one"]["balanced"]), 8)
            self.assertEqual(a["one"]["allRows"]["correct"], 6)

    def test_positive_contrast_can_collapse(self):
        from readback_contrast import describe, details

        keys = np.zeros((1, 2, 2, 2))
        keys[0, 0, :, :] = [1, 0]
        keys[0, 1, :, :] = [-1, 0]
        y = np.array([[[0.8, 0.6], [0.6, 0.8]]])
        m, p, c = details(y, keys)
        np.testing.assert_allclose(m, p)
        self.assertGreater(c[0], 0)
        self.assertEqual(describe(m)["collapsePositive"], 1)
        self.assertEqual(describe(m)["complete"], 0)
