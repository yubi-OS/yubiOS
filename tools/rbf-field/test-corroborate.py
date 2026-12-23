"""Cross-check the cost decisions by summing complete response patterns."""

import importlib
import unittest
from functools import lru_cache

d = importlib.import_module("corroborate-discover")
q = d.q


class TestPolicy(unittest.TestCase):
    def test_enumeration(self):
        p = d.freeze()
        for index, table in enumerate(p["tables"]["joint"]):
            prior = p["fit"]["prior"][index // 2]
            weights = [
                (s, y, m * (prior if y == index % 2 else 1 - prior))
                for y, row in enumerate(p["probabilities"])
                for s, m in row.items()
            ]

            @lru_cache(None)
            def best(h):
                # Unnormalized utility across all events compatible with h.
                mass = [
                    sum(
                        m
                        for s, t, m in weights
                        if y == t and all(b == "-" or a == b for a, b in zip(s, h))
                    )
                    for y in range(2)
                ]
                action, actor, confidence = table[h]
                self.assertAlmostEqual(mass[actor], max(mass))
                self.assertAlmostEqual(confidence, max(mass) / sum(mass))
                offers = {-1: max(mass)}
                for j, b in enumerate(h):
                    if b == "-":
                        offers[j] = sum(
                            best(q.observe(h, j, t)) for t in (0, 1)
                        ) - 0.05 * sum(mass)
                self.assertAlmostEqual(offers[action], max(offers.values()))
                return max(offers.values())

            best(q.EMPTY)
            self.assertEqual(best.cache_info().currsize, 27)

    def test_complementarity(self):
        policy = q.freeze()
        f = dict(policy["fit"], prior=[0.5], parity=0.95, witness=0.5)
        self.assertEqual(q.solve(f, 0, 0, "greedy")["---"][0], -1)
        self.assertEqual(q.solve(f, 0, 0, "joint")["---"][0], 1)
        self.assertEqual(q.solve(f, 0, 1, "joint", price=0.3)["---"][:2], [-1, 1])
        self.assertRaises(ValueError, q.observe, "0--", 0, 1)
        self.assertRaises(ValueError, q.observe, "---", 0, 2)

    def test_fresh_only(self):
        policy = q.freeze()
        prior = (["Alice", "helped", "Bob"], 0)
        for mode in q.MODES:
            seen = set()

            def read(j):
                self.assertNotIn(j, seen)
                seen.add(j)
                return 1

            row = q.run(policy, prior, mode, read)
            self.assertEqual(len(seen), len(row["paid"]))
            self.assertFalse(row["verified"])
            if mode in ("dedup", "double"):
                self.assertEqual(seen, {0})
            if mode == "never":
                self.assertFalse(seen)
            if mode == "joint":
                self.assertEqual(seen, {1, 2})
        one = policy["tables"]["dedup"][0]["1--"]
        self.assertEqual(one, policy["tables"]["never"][0]["1--"])
        self.assertNotEqual(one, policy["tables"]["double"][0]["1--"])


if __name__ == "__main__":
    unittest.main()
