"""Controls for the fresh source-only agreement test."""

import unittest

from nexus_logic import RULES, cases, fixture, reference, report, seal
from q58_runtime import SourceIndex, pair_status


class LogicalFeasibility(unittest.TestCase):
    def test_frozen_inputs(self):
        self.assertEqual(
            seal(), "c4e42d4f14103ae3c768851d9e090c83e10dc954b1bc7452644751eb941b411e"
        )
        bundles = {tuple(lines) for _, _, _, lines, _ in cases()}
        self.assertEqual(len(bundles), 768)

    def test_identity_needs_a_rule(self):
        for rule in RULES:
            expected = "same" if rule == "actual" else "ambiguous"
            for block in (0, 13):
                lines, queries = fixture(block, rule, "duplicate")
                self.assertEqual(
                    pair_status(SourceIndex(lines).answer(queries[0])), expected
                )

    def test_opposition_is_scoped(self):
        for rule in RULES:
            for variant in ("quoted_reverse", "unspecified", "elsewhere", "duplicate"):
                self.assertEqual(
                    reference(rule, variant)[0], reference(rule, "single")[0]
                )
            opposite = "inconsistent" if rule == "actual" else "supported"
            self.assertEqual(reference(rule, "reverse")[0], [opposite, opposite])
            self.assertEqual(reference(rule, "deny_forward")[0], ["inconsistent"] * 2)
            self.assertEqual(
                reference(rule, "deny_reverse")[0], ["supported", "contradicted"]
            )

    def test_budget_and_replay(self):
        lines, queries = fixture(3, "actual", "unspecified")
        index = SourceIndex(lines)
        q = queries[1]
        self.assertEqual(index.answer(q, budget=1)["prediction"], "defer")
        answer = index.answer(q, budget=2)
        self.assertEqual(answer["prediction"], "contradicted")
        self.assertEqual(answer["bindings"], {"inconsistent": 1, "contradicted": 1})
        self.assertTrue(index.replay(q, answer, budget=2))
        answer["certificate"]["trials"].pop()
        self.assertFalse(index.replay(q, answer, budget=2))

    def test_truth_table_agreement(self):
        data = report()
        result = data["totals"]
        self.assertEqual(result["correct"], 1536)
        self.assertEqual(result["replayed"], result["queries"])
        self.assertEqual(result["pair_correct"], 384)
        self.assertEqual(result["possible"], 1080)
        self.assertEqual(result["false_exclusions"], 0)
        checks = data["defer_checks"]
        self.assertEqual(checks["citation_deferrals"], 768)
        self.assertEqual(checks["budget_deferrals"], 96)


if __name__ == "__main__":
    unittest.main()
