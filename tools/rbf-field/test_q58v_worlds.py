"""Reference checks for Q58 follow-up. No call to the model in oracle tests."""

import unittest
from collections import Counter

import q58v_worlds as w


class TruthTables(unittest.TestCase):
    def test_digit_masks(self):
        for k, masks in enumerate(w.EQ):
            self.assertEqual(sum(masks), w.ALL)
            for digit, mask in enumerate(masks):
                self.assertEqual(mask.bit_count(), 4**7)
                for i in (0, 1, 2507, 777, 4**8 - 1):
                    self.assertEqual((mask >> i) & 1, int(i // (4**k) % 4 == digit))

    def test_joint_bridge(self):
        columns = [
            (w.Fact(0), w.Fact(1), w.Fact(0, hide=1)),
            (w.Fact(0), w.Fact(1), w.Fact(0)),
            (w.Fact(0), w.Fact(1), w.Fact(1)),
        ]
        verdicts = [w.reference(fs, [0, 1], [])[1] for fs in columns]
        self.assertEqual(
            list(verdicts[0].values()), ["distinct", "ambiguous", "ambiguous"]
        )
        for v in verdicts[1:]:
            self.assertEqual(Counter(v.values()), {"same": 1, "distinct": 2})

    def test_unit_total_sensitivity(self):
        facts = [w.Fact(value=1)] * 3
        self.assertEqual(w.reference(facts, [], [])[2], 3)
        self.assertEqual(w.reference(facts, [0], [])[2], 0)
        self.assertEqual(w.reference([w.Fact()] * 3, [], [])[2], 0)

    def test_negating_zero(self):
        self.assertEqual(
            w.reference([w.Fact(value=0, denied=True)], [0], [w.Fact(direction=1)])[0],
            ["contradicted"],
        )
        self.assertEqual(
            w.reference([w.Fact(value=0)], [0], [w.Fact(direction=1)])[0], ["unknown"]
        )

    def test_input_pairing(self):
        cases = list(w.panel())
        self.assertEqual(len(cases), 816)
        for a, b in zip(cases[::2], cases[1::2], strict=True):
            self.assertEqual(a["queries"], b["queries"])
            self.assertEqual(a["facts"], [f._replace(hide=0) for f in b["facts"]])
            self.assertEqual(a["positions"], b["positions"])
            self.assertNotEqual(a["lines"], b["lines"])


class SourceChecks(unittest.TestCase):
    def test_matched_controls(self):
        from q58_runtime import SourceIndex, relation

        for name, facts, limits in w.scenarios():
            for masked in (False, True):
                row = w.bundle(3, name, facts, limits, masked)
                idx = SourceIndex(row["lines"])
                answers, pairs, _ = w.expected(row)
                for q, label in zip(row["queries"], answers, strict=True):
                    result = idx.answer(q)
                    if name == "over_budget" and masked:
                        self.assertEqual(result["prediction"], "defer")
                        self.assertEqual(result["required"], 1024)
                        result = idx.answer(q, budget=1024)
                    self.assertEqual(result["prediction"], label)
                    self.assertEqual(result["records"], row["positions"])
                    for (i, j), target in pairs.items():
                        self.assertEqual(relation(result, i, j), target)

    def test_omission_vs_loss(self):
        from collections import defaultdict

        spec = next(s for s in w.scenarios() if s[0] == "collision")
        row = w.bundle(9, *spec, False)
        outcomes = defaultdict(Counter)
        self.assertEqual(w.expected(row)[0], ["inconsistent"] * 2)
        w.completeness(row, row["queries"], outcomes)
        self.assertEqual(outcomes["missing_citation"], {"defer": 2})
        self.assertEqual(outcomes["omit_one_reverse"], {"inconsistent": 2})
        self.assertEqual(outcomes["omit_bound"], {"supported": 2})
        self.assertEqual(
            outcomes["omit_both_reverse"], {"supported": 1, "contradicted": 1}
        )


if __name__ == "__main__":
    unittest.main()
