"""Finite-design invariants for Q59 source acquisition."""

import itertools
import json
import unittest
from pathlib import Path

import q59_joint as joint


class TestWorlds(unittest.TestCase):
    def test_copy_or_return_depends_on_occurrence_rule(self):
        def outcome(a, b, c, rule):
            return joint.solve(joint.render((a, b, c, rule, 3, 6)))[:2]

        self.assertEqual(outcome(0, 0, 0, 0), ("contradicted", ("000",)))
        self.assertEqual(outcome(0, 1, 0, 0), ("inconsistent", ()))
        for inactive in [1, 2]:
            self.assertEqual(outcome(0, 1, 0, inactive), ("supported", ("010", "012")))
            self.assertEqual(outcome(0, 0, 0, inactive), ("unknown", joint.PARTS))

    def test_bridge_infeasible_even_with_perfect_pair_decisions(self):
        claim, parts, _ = joint.solve(joint.render((0, 2, 4, 0, 3, 6)))
        self.assertEqual(claim, "contradicted")
        self.assertEqual(parts, ("010", "011"))
        self.assertEqual(joint.pairwise(parts), ("010", "011", "012"))

    def test_claim_can_depend_on_partition(self):
        claim, parts, coupling = joint.solve(joint.render((0, 3, 5, 1, 3, 6)))
        self.assertEqual((claim, parts), ("unknown", ("011", "012")))
        self.assertEqual(coupling, (("011", False), ("011", True), ("012", True)))

    def test_card_order_does_not_change_full_logic(self):
        expected = joint.reference((5, 0, 0), True, False)
        for cards in itertools.permutations((6, 0, 5)):
            self.assertEqual(joint.solve(joint.render((5, 0, 0) + cards)), expected)

    def test_reject_out_of_domain(self):
        for row in [(0, 0, 0, 1, 2, 3), (0, 1, 2, 4, 5, 6)]:
            with self.assertRaises(ValueError):
                joint.solve(joint.render(row))
        lines = joint.render((0, 0, 0, 1, 3, 6))
        lines[0] = lines[0].replace("3 bowls", "1 bowl")
        with self.assertRaises(ValueError):
            joint.solve(lines)


class TestAcquisition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.labels = {
            r: joint.reference(r[:3], 0 in r[3:], 3 in r[3:])[2] for r in joint.design()
        }
        cls.plan = staticmethod(joint.optimize(cls.labels))

    def test_budget_and_failed_read(self):
        self.assertEqual(joint.read(self.plan, lambda _: self.fail(), 0), (None, []))
        for absent in [None, "a forged card"]:
            answer, trace = joint.read(self.plan, lambda _, failed=absent: failed)
            self.assertIsNone(answer)
            self.assertEqual(len(trace), 1)

    def test_adaptive_without_future_visibility(self):
        row = (0, 1, 4, 0, 3, 6)
        lines = joint.render(row)
        # Certify conflict after reading two reports and the first rule.
        answer, trace = joint.read(
            self.plan, lambda i: lines[i] if i in (0, 1, 3) else self.fail(i), 3
        )
        self.assertEqual(answer, ())
        self.assertEqual(trace, [0, 1, 3])
        self.assertIsNone(joint.read(self.plan, lines.__getitem__, 2)[0])

    def test_minima_against_direct_disagreement_sets(self):
        # A certificate must hit every difference set to a changed answer.
        for row in [
            (0, 1, 4, 0, 3, 6),
            (0, 0, 0, 3, 0, 6),
            (0, 3, 5, 1, 3, 6),
            (0, 2, 4, 0, 3, 6),
        ]:
            differences = {
                sum(1 << i for i in range(6) if other[i] != row[i])
                for other, val in self.labels.items()
                if val != self.labels[row]
            }
            best = min(
                m.bit_count() for m in range(64) if all(m & d for d in differences)
            )
            cert = joint.minimum(self.plan, row)
            self.assertEqual(len(cert), best)
            self.assertTrue(all(sum(1 << i for i in cert) & d for d in differences))

    def test_complete_receipt(self):
        root = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q59"
        receipt = json.loads((root / "joint.json").read_text())
        self.assertEqual(json.loads(json.dumps(joint.report())), receipt)
        self.assertEqual(receipt["bundles"], 11664)
        for target in receipt["targets"].values():
            self.assertEqual(
                target["optimal_by_budget"],
                target["comparison"]["adaptive"]["delivered_by_budget"],
            )


if __name__ == "__main__":
    unittest.main()
