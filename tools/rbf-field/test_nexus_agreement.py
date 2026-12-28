import itertools
import unittest
from statistics import pvariance

from nexus_agreement import (
    TRIPLES,
    dependence,
    gap_weights,
    noise,
    panel,
    report,
    score_triple,
    tally,
)

BASE = TRIPLES["base"]


def example(y, a, b, c, gap=0.02, group="A/B"):
    return {
        "truth": y,
        "first": a,
        "cosine": b,
        "hard": c,
        "novoice": b,
        "q56": c,
        "pair": a,
        "gap": gap,
        "group": group,
        "order": "actor_first",
        "voice": None,
    }


class AgreementTests(unittest.TestCase):
    def test_covariance(self):
        # Independent three-way factorial, exact clones, and no variation.
        rows = [example(0, *bits) for bits in itertools.product(range(2), repeat=3)]
        res = dependence(rows, BASE)
        self.assertEqual(res["variance_ratio"], 1.0)
        self.assertEqual(res["independence_expected_all_wrong"], 1.0)
        clones = [example(1, i, i, i) for i in range(2)]
        self.assertEqual(dependence(clones, BASE)["variance_ratio"], 3.0)
        # Holding out truth as a cell removes pure between-label variation.
        constants = [example(i, 1 - i, 1 - i, 1 - i) for i in range(2)]
        self.assertIsNone(dependence(constants, BASE)["variance_ratio"])

    def test_within_cell_scatter_and_bootstrap(self):
        x = [example(1, 1, 0, 1), example(1, 0, 1, 1), example(1, 0, 0, 0)]
        y = [example(0, k, 0, k, group="A/C") for k in (0, 1)]
        rows = x + y
        r = dependence(rows, BASE, 60)
        full = diag = 0
        for cell in (x, y):
            errors = [[row[k] - row["truth"] for k in BASE] for row in cell]
            full += len(cell) * pvariance(map(sum, errors))
            diag += len(cell) * sum(map(pvariance, zip(*errors)))
        self.assertAlmostEqual(r["variance_ratio"], full / diag)
        self.assertEqual(r, dependence(rows[::-1], BASE, 60))
        self.assertEqual(r["valid_resamples"], 60)
        self.assertEqual(r["ratio_interval_95"][1], 2.0)

    def test_exact_flip_expectations(self):
        # Check every local pattern against enumerating all three possible flips.
        for y, a, b, c in itertools.product(range(2), repeat=4):
            r = example(y, a, b, c)
            votes = [a, b, c]
            self.assertEqual(tally(dict(zip(BASE, votes)), BASE), tally(r, BASE))
            for p in (0, 0.25, 0.5, 1):
                ref = {
                    "unanimous": 0,
                    "all_wrong": 0,
                    "majority_correct": 0,
                    "q56_errors_in_disagreements": 0,
                }
                for i in range(4):
                    weight = p / 3 if i < 3 else 1 - p
                    changed = [v ^ (j == i) for j, v in enumerate(votes)]
                    ref["unanimous"] += weight * (len(set(changed)) == 1)
                    ref["all_wrong"] += weight * (y not in changed)
                    ref["majority_correct"] += weight * (changed.count(y) >= 2)
                    ref["q56_errors_in_disagreements"] += weight * (
                        len(set(changed)) > 1 and c != y
                    )
                measured = noise([r], p)
                for key, value in ref.items():
                    self.assertAlmostEqual(measured["expected_" + key], value)

    def test_dissensus_review_and_tied_gaps(self):
        rows = [
            example(0, 1, 1, 1, 0),
            example(0, 0, 0, 1),
            example(1, 0, 0, 1),
        ]
        r = score_triple(rows, BASE)
        self.assertEqual(r["all_wrong"], 1)
        self.assertEqual(
            r["majority"], {"correct": 1, "repairs_vs_q56": 1, "harms_vs_q56": 1}
        )
        self.assertEqual(r["review"]["q56_errors_in_disagreements"], 1)
        self.assertEqual(r["review"]["q56_errors_in_unanimity"], 1)
        self.assertEqual(r["review"]["q56_errors_at_equal_budget_low_gap"], 1.5)
        self.assertEqual(gap_weights([1, 1, 2], 1), [0.5, 0.5, 0.0])
        self.assertEqual(gap_weights([1, 1, 2], 0), [0.0, 0.0, 0.0])

    def test_incomplete_records(self):
        missing = {"id": "x", "valid": False, "first": None}
        self.assertEqual(panel([missing])["excluded_ids"], ["x"])
        with self.assertRaises(ValueError):
            panel([dict(example(1, 0, 0, 1), first=None)])
        with self.assertRaises(ValueError):
            panel([example(1, 0, 0, 1, gap=float("nan"))])
        with self.assertRaises(ValueError):
            report([missing, missing])


if __name__ == "__main__":
    unittest.main()
