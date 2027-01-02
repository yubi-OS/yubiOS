"""Repetition increases citation cost without certifying a transfer limit."""

import unittest

from powers_logic import report


class RepeatedPremises(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = report()

    def test_repetition_and_order(self):
        total = self.result["totals"]
        self.assertEqual(total["bundles"], 960)
        self.assertEqual(total["correct"], 1920)
        self.assertEqual(total["replays"], 1920)
        self.assertEqual(total["permuted_queries"], 1680)
        self.assertEqual(total["permutation_changes"], 0)

    def test_cost_and_missing_fact(self):
        for n in (1, 4, 8, 12, 24):
            stats = self.result["counts"][str(n)]
            self.assertEqual(stats["indexed_lines"], 192 * n + 240)
            self.assertEqual(stats["fact_citations"], 384 * n + 192)
            self.assertEqual(stats["withheld_forward_deferrals"], 192)

    def test_rule_and_duplicate_identity(self):
        total = self.result["totals"]
        self.assertEqual(total["duplicates_ambiguous"], 288)
        self.assertEqual(total["duplicates_same"], 96)
        self.assertEqual(total["contradicted_to_unknown"], 120)
        self.assertEqual(total["inconsistent_to_supported"], 120)
        labels = self.result["labels_forward_reverse"]
        self.assertEqual(labels["actual"]["reverse"], ["inconsistent"] * 2)
        self.assertEqual(labels["actual"]["single"], ["supported", "contradicted"])
        for rule in ("quoted", "planned", "omitted"):
            self.assertEqual(labels[rule]["single"], ["supported", "unknown"])
            self.assertEqual(labels[rule]["reverse"], ["supported"] * 2)
