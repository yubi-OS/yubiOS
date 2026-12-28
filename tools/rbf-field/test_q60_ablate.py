"""Synthetic checks for matched-supervision controls. No evaluation data."""

import unittest
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
from q55_frames import PEOPLE
from q55_freeze import digest
from q55b_generate import phrase
from q60_ablate import _draws, _paired, _score, refits


class Refits(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(606009)
        self.base = SimpleNamespace(
            mean=rng.normal(size=5), axes=rng.normal(size=(2, 5, len(PEOPLE)))
        )
        self.x = rng.normal(size=(8, 5))
        f = {
            "actor": "Aria",
            "recipient": "Milo",
            "verb": "give",
            "count": 4,
            "item": "tickets",
            "negative": False,
        }
        self.rows = [
            {
                "gold": f if i < 4 else dict(f, actor="Milo", recipient="Aria"),
                "position": (-1) ** i,
                "voice": (-1) ** (i // 2),
            }
            for i in range(8)
        ]

    def test_augmented_system(self):
        original = self.base.axes.copy()
        result = refits(self.rows, self.x, self.base)
        np.testing.assert_equal(self.base.axes, original)
        x = self.x - self.base.mean
        h = np.array([-0.5, -0.5, 0.5, 0.5] * 2)
        full = np.hstack((x, x * h[:, None]))
        t = np.zeros((8, len(PEOPLE)))
        for j in range(8):
            a = 1 if j < 4 else -1
            t[j, PEOPLE.index("Aria")] = a
            t[j, PEOPLE.index("Milo")] = -a
        lhs = np.vstack(
            (full, (full[:4] - full[4:]) / np.sqrt(2.0), np.sqrt(0.05) * np.eye(10))
        )
        for name, bias in (("refit", 0), ("adapted", 1)):
            rhs = np.vstack(
                (
                    t,
                    np.sqrt(2.0) * t[:4],
                    np.sqrt(0.05) * bias * original.reshape(10, -1),
                )
            )
            direct = np.linalg.lstsq(lhs, rhs, rcond=None)[0]
            np.testing.assert_allclose(
                result[name].axes.reshape(10, -1), direct, atol=1e-11, rtol=0
            )

    def test_partner_consistency(self):
        for key in ("voice", "position"):
            bad = deepcopy(self.rows)
            bad[0][key] *= -1
            with self.assertRaisesRegex(ValueError, "role pair"):
                refits(bad, self.x, self.base)
        bad = deepcopy(self.rows)
        bad[1]["gold"] = dict(bad[1]["gold"], negative=True)
        with self.assertRaises(ValueError):
            refits(bad, self.x, self.base)

    def test_stratified_resampling(self):
        for n in (256, 512):
            d = _draws(n)
            self.assertEqual(d.shape, (20000, n // 16))
            np.testing.assert_array_equal(
                d // 8, np.broadcast_to(np.arange(n // 16) // 8, d.shape)
            )
            a = np.arange(n) < 128
            change = _paired(a, np.zeros(n, bool), d)
            self.assertEqual(change["interval_pp"], [12800 / n] * 2)
            self.assertEqual(change["repairs"], 128)

    def test_no_frames_stay_in_denominator(self):
        g = self.rows[0]["gold"]
        rows = [{"text": str(i), "gold": g} for i in range(256)]
        table = {
            digest(r["text"]): {
                name: "unknown" if i % 2 else phrase(g)
                for name in (
                    "q56",
                    "refit",
                    "adapted",
                    "role_only",
                    "joint_1024",
                    "joint_1536",
                )
            }
            for i, r in enumerate(rows)
        }
        out = _score(rows, table)
        self.assertEqual(out["arms"]["refit"]["hits"], [128] * 4)
        self.assertEqual(
            out["paired"]["adapted__q56"]["direction"]["interval_pp"], [0.0, 0.0]
        )
        table.pop(digest("127"))
        with self.assertRaisesRegex(ValueError, "coverage"):
            _score(rows, table)
