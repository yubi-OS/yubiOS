import unittest
from itertools import permutations
import numpy as np
from fact_checks import controls, bindings, triple_status
from subword_bridge import improve


class Checks(unittest.TestCase):
    def test_rubric(self):
        self.assertEqual(controls()["source"], {"supported": 24})

    def test_bound(self):
        gold = {"A": (97, "m"), "B": (101, "m")}
        for text, status in [
            ("B=101 m; A=97 m", "supported"),
            ("A=101 m; B=97 m", "contradiction"),
            ("A=97 kg;B=101 m", "contradiction"),
            ("A=97 m", "unresolved"),
            ("A=97 m;A=101 m", "conflict"),
            ("A=-97 m; B=101 m", "contradiction"),
        ]:
            self.assertEqual(bindings(text, gold), status)

    def test_role(self):
        for s, expected in [
            ("Ari hired Bea", "supported"),
            ("Bea was hired by Ari", "supported"),
            ("Bea hired Ari", "contradiction"),
            ("Bea was not hired by Ari", "unresolved"),
            ("Ari hired Bea. Bea hired Ari.", "conflict"),
        ]:
            self.assertEqual(triple_status(s, "Ari", "hired", "Bea"), expected)

    def test_selection(self):
        table = {"ok": [0, 1], "bad": [1, 0], "better": [0.5, 0.5]}
        pick = lambda keys: improve(
            None,
            keys,
            np.array([1, 0]),
            lambda ss: [table[t] for t in ss],
            role=lambda s: float(s != "bad"),
        )
        for order in permutations(table):
            self.assertEqual(pick(order)[0], "better")
        self.assertIsNone(pick(["bad"]))


if __name__ == "__main__":
    unittest.main()
