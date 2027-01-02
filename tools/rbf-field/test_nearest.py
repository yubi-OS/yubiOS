"""Validation controls, including deliberate tie, order and denominator errors."""

import unittest
import numpy as np
from nearest_data import block, N, check
from nearest_freeze import nearest, unit
from nearest_audit import score, interval, public_join


class Controls(unittest.TestCase):
    def test_vocabulary_and_shapes(self):
        check()
        seen = set()
        for i in range(N):
            text, events, state, ids, order = block(i)
            self.assertEqual(len(events), 24)
            self.assertEqual(sorted(order), list(range(72)))
            self.assertEqual(len(ids), 20)
            self.assertEqual(len(set(ids)), 20)
            self.assertEqual(state.count("single"), 8)
            self.assertEqual(len(text["keys"]), 40)
            self.assertEqual(len(text["queries"]), 96)
            for s in text.values():
                self.assertFalse(seen.intersection(s))
                seen.update(s)
            for j, t in enumerate(ids):
                self.assertEqual(text["keys"][2 * j], " ".join(events[t]))
                self.assertEqual(events[t ^ 1], events[t][::-1])

    def test_closest_individual_not_mean(self):
        v = np.eye(1024)[:4]
        keys = np.stack([v[0], -v[0], v[0] + v[1], v[0] + v[2]])
        self.assertEqual(nearest(v[:1], keys)[0].item(), 0)
        self.assertEqual(nearest(v[:1], keys[::-1])[0].item(), 1)
        self.assertEqual(nearest(v[:1] * 1e-4, keys * 4)[0].item(), 0)
        self.assertEqual(nearest(v[:1], keys[[0, 0, 2, 3]])[0].item(), 0)
        with self.assertRaises(ValueError):
            nearest(v[:1], keys[[0, 1, 0, 2]])
        for x in (np.zeros((1, 1024)), np.full((1, 1024), np.nan)):
            with self.assertRaises(ValueError):
                unit(x)

    def test_shared_wrong_is_stricter_than_both_wrong(self):
        target = np.arange(4)[None, :]
        # Repaired same wrong, wrong in two ways, broken joint hit, shared miss retained.
        pred = np.array([[[0, 1, 1], [1, 0, 3], [3, 2, 2], [2, 2, 2]]])
        result = score(target, pred, np.ones_like(target), np.zeros((5, 1), int))
        self.assertEqual(result["bothWrong"], 3)
        self.assertEqual(result["recovery"]["denominator"], 2)
        self.assertEqual(result["recovery"]["estimate"], 0.5)
        self.assertEqual(result["jointLoss"]["numerator"], 1)
        self.assertEqual(result["accuracy"]["estimate"], 0.5)
        weighted = score(target, pred, np.array([[4, 0, 0, 1]]), np.zeros((5, 1), int))
        self.assertEqual(weighted["recovery"]["estimate"], 0.8)

    def test_undefined_and_ratio_of_totals(self):
        d = np.array([[0, 0], [0, 1], [1, 1]])
        r = interval([0, 3], [0, 4], d)
        self.assertEqual(r["undefined"], 1)
        self.assertEqual(r["estimate"], 0.75)
        self.assertIsNone(interval([0, 0], [0, 0], d)["ci"])
        self.assertEqual(interval([1, 0], [1, 3], d)["estimate"], 0.25)

    def test_independent_join(self):
        _, _, state, ids, order = block(0)
        local = [
            [ids.index(token // 3) if token // 3 in ids else 0] * 3 for token in order
        ]
        data = {"local": local, "minGap": 0.01}
        req = []
        for j in range(48):
            t = j // 2
            s = state[t // 2]
            req.append(
                [
                    j,
                    t if t in ids else ids[0],
                    dict(single="yes", missing="no").get(s, s),
                    12 if s == "single" else 0,
                ]
            )
        y, p, c, _ = public_join(0, data, req)
        self.assertTrue((p == y[:, None, None]).all())
        self.assertEqual(c.sum(), 32)
        req[0][2] = "invalid"
        with self.assertRaises(AssertionError):
            public_join(0, data, req)


if __name__ == "__main__":
    unittest.main()
