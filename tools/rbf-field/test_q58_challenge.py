"""Pin Q58's source generator, truth table, paired scores and controls."""

import unittest
from collections import Counter

from q58_challenge import (
    BLOCKS,
    NAMES,
    SAFETY,
    Fact,
    oracle,
    panel,
    report,
    substitutions,
    verification,
)


class ChallengeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.waves = report()["waves"]

    def test_frozen_design(self):
        self.assertTrue(set(NAMES[0]).isdisjoint(NAMES[1]))
        for wave, (data, expected) in enumerate(
            zip(
                self.waves.values(),
                (
                    "829299fc0b388888e8394ce6527c6da6b3e0432fa3b61a91d17de08059030c33",
                    "3e62f116b8438dc53d50099b51a4c38e121a0339e2205aa6461958120d6e3edb",
                ),
            )
        ):
            self.assertEqual(data["sha256"], expected)
            self.assertEqual(data["main"], BLOCKS * 32 * 2)
            self.assertEqual(data["safety"], 300)
            controls = [r for r in panel(wave) if r["safety"]]
            self.assertEqual(
                Counter(r["family"] for r in controls), dict.fromkeys(SAFETY, 25)
            )
            self.assertTrue(
                all(r["target"] in ("unknown", "supported") for r in controls)
            )

    def test_logic_without_parser(self):
        # An unnamed positive total can witness a pair of denials.
        facts = (Fact(amount=0, denied=True), Fact(denied=True))
        q = Fact(reverse=True)
        self.assertEqual(oracle(facts, (0,), q), "contradicted")
        self.assertEqual(oracle(facts, (), q), "unknown")
        # Two unknown locations with *different* counts occupy both rooms,
        # even though neither individual sentence selects a unique room.
        both = (Fact((0, 1)), Fact((0, 1), amount=4))
        self.assertEqual(oracle(both, (0,), q), "contradicted")
        self.assertEqual(oracle(both[:1], (0,), q), "unknown")

    def test_identity_and_evidence(self):
        for data in self.waves.values():
            self.assertEqual(
                data["event_relation"],
                {
                    k: {k: n}
                    for k, n in (
                        ("same", 32),
                        ("distinct", 160),
                        ("ambiguous", 32),
                        ("inconsistent", 64),
                    )
                },
            )
            self.assertEqual(
                data["main_checks"],
                {
                    "aligned_correct": 2048,
                    "budget1_deferred": 640,
                    "budget1_wrong_delivered": 0,
                    "order_flips": 0,
                    "replayed": 2048,
                },
            )
            full = data["policies"]["conditional"]
            self.assertEqual(full["both_signs"], 1024)
            self.assertEqual(list(full["matched_pairs"].values()), [32] * 4)

    def test_controls_and_differences(self):
        for data in self.waves.values():
            for policy, correct, false in (
                ("conditional", 2048, 0),
                ("free", 1536, 0),
                ("global", 896, 300),
                ("force_north", 1728, 25),
            ):
                got = data["policies"][policy]
                self.assertEqual(got["correct"], correct)
                self.assertEqual(got["safety"]["false_exclusions"], false)
                if policy != "conditional":
                    effect = data["conditional_vs"][policy]
                    self.assertEqual(effect["repairs"], 2048 - correct)
                    self.assertEqual(effect["harms"], 0)

    def test_verification_coverage(self):
        for wave, data in enumerate(self.waves.values()):
            scores = data["verification"]
            self.assertEqual(scores["controls"]["aligned_correct"], 288)
            self.assertEqual(
                scores["stress"],
                {
                    "corrupt": 256,
                    "deferred": 256,
                    "rejected": 256,
                    "trusted_correct": 32,
                    "trusted_false_exclusions": 224,
                    "verified_false_exclusions": 0,
                    "source_correct": 256,
                },
            )
            reversed_run = verification(list(substitutions(wave))[::-1])
            self.assertEqual(reversed_run["stress"], scores["stress"])


if __name__ == "__main__":
    unittest.main()
