"""Q52 numerical invariants. No held-out outcomes or private weights required."""

import unittest

import numpy as np
from q51_model import slots
from q52_data import N, block
from q52_freeze import verify
from q52_model import Reader, bank_inputs, route, unit
from ssm_cli import run


class SelectorTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(5214)
        self.x = unit(rng.normal(size=(16, 1024)))
        self.k = unit(rng.normal(size=(5, 20, 1024)))
        self.reader = Reader.__new__(Reader)
        self.w = {
            "coef": rng.normal(size=(1024, 4)) * 0.08,
            "intercept": np.array([1.0, 0.5, 0.9, 1.0]),
            "center": np.zeros(6),
            "spread": np.ones(6),
            "cal": np.zeros(6),
            "bias": np.array(1.0),
        }
        self.reader.w = self.w

    def test_fallback(self):
        f = bank_inputs(self.x, self.k)
        for self.w["intercept"][2], self.w["bias"] in [
            (-2, np.array(3.0)),
            (1, np.array(0.0)),
        ]:
            m, _, _, sw, *_ = route(f, self.w)
            self.assertFalse(sw.any())
            np.testing.assert_array_equal(m, f["base"])

    def test_parity(self):
        f = bank_inputs(self.x, self.k)
        m, c, v, sw, *_ = route(f, self.w)
        self.assertTrue(sw.any())
        np.testing.assert_allclose(
            verify(self.x, self.k, self.w, slots(f, m)), m, atol=1e-12
        )
        for j, x in enumerate(self.x):
            r = self.reader.propose(x, self.k)
            self.assertEqual(r["slot"], slots(f, m)[j])
            self.assertAlmostEqual(r["confidence"], c[j])
        swap = self.k[
            :, [2, 3, 0, 1, 8, 9, 10, 11, 4, 5, 6, 7, 16, 17, 18, 19, 12, 13, 14, 15]
        ]
        flipped = bank_inputs(self.x[::-1], swap)
        y, confidence, value, switched, *_ = route(flipped, self.w)
        np.testing.assert_allclose(m, -y[::-1], atol=1e-12)
        np.testing.assert_allclose(c, confidence[::-1], atol=1e-12)
        np.testing.assert_allclose(v, value[::-1], atol=1e-12)
        np.testing.assert_array_equal(sw, switched[::-1])

    def test_budget(self):
        batch = {
            "vectors": self.x.tolist(),
            "bank": self.k.tolist(),
            "events": [[str(i), "helped", "Ann"] for i in range(5)],
            "budget": 8,
        }
        r = run("acquire", batch, self.reader)
        self.assertEqual(len(set(r["checks"])), 8)
        self.assertEqual(self.reader.acquire(self.x, self.k, 0)["checks"], [])
        for b in [-1, True, 17, 0.5]:
            with self.assertRaises(ValueError):
                self.reader.acquire(self.x, self.k, b)
        with self.assertRaises(ValueError):
            self.reader.acquire(self.x, self.k, 2, [0] * 16)
        with self.assertRaises(ValueError):
            run("acquire", dict(batch, evidence={}), self.reader)

    def test_tie_and_bad_inputs(self):
        k = np.repeat(self.k[:1], 2, axis=0)
        self.assertEqual(self.reader.propose(self.x[0], k)["slot"], -1)
        self.assertEqual(self.reader.acquire(self.x, k, 8)["checks"], [])
        for x in [np.zeros(1024), np.ones(512), np.repeat(np.nan, 1024)]:
            with self.assertRaises(ValueError):
                self.reader.propose(x, k)

    def test_inventory(self):
        for i in range(N):
            texts, pools, _ev, state, ids, q = block(i)
            self.assertEqual(len(set(texts)), 168)
            self.assertEqual(len(set(ids)), 10)
            for tag, pool in pools.items():
                self.assertEqual(len(pool), 10 if tag == "oneway" else 16)
                targets = [q[j][1] for j in pool if q[j][1] >= 0]
                self.assertEqual(len({t // 2 for t in targets}), 6)
                self.assertEqual(
                    sum(state[t // 2] == "yes" for t in targets),
                    3 if tag == "oneway" else 6,
                )
            for j in pools["former"]:
                if q[j][1] < 0:
                    continue
                _, t, _, v, last = q[j]
                alt = next(z for z in q if z[1] == (t ^ 1) and z[2] == "former")
                self.assertEqual(alt[3:], (v, 1 - last))
