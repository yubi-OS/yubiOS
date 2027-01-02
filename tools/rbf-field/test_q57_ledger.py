"""Source inference and independent exhaustive checks for scoped direction."""

import itertools
import unittest

from q56v_ledger import atom
from q57_ledger import SHIFT_LIMIT, judge, read
from q57_ledger_bench import report, restriction, truth, wording

SPEC = ("Aria", "June", "send", "maps", 3, "Monday")
F = "On Monday morning, Aria sent exactly 3 maps to June."
R = "On Monday morning, June sent exactly 3 maps to Aria."
LICENSE = "No more than one shipment of maps between June and Aria occurred on Monday morning."


class ScopeBindingTests(unittest.TestCase):
    def test_no_hidden_scope_or_metadata(self):
        direct, reverse = atom("fake-a", "AB"), atom("fake-b", "BA")
        for text in (
            "",
            "Several handoffs were possible during this shift.",
            "Perhaps " + SHIFT_LIMIT,
        ):
            self.assertEqual(judge([direct], reverse, text, "conditional"), "unknown")
        self.assertEqual(
            judge([direct], reverse, SHIFT_LIMIT, "conditional"), "contradicted"
        )
        self.assertEqual(judge([direct], reverse, SHIFT_LIMIT, "free"), "unknown")
        self.assertEqual(
            judge(
                [direct, dict(direct, actor="Alex")],
                reverse,
                SHIFT_LIMIT,
                "conditional",
            ),
            "defer",
        )
        self.assertEqual(judge([direct], reverse, "", "global"), "contradicted")
        with self.assertRaises(ValueError):
            judge([direct], reverse, "", "oracle")

    def test_report_fidelity(self):
        for order in itertools.permutations((F, LICENSE, R)):
            result = read(order, R)
            self.assertEqual(result["prediction"], "inconsistent")
            for span, original in zip(result["spans"], order):
                self.assertEqual("\n".join(order)[slice(*span["range"])], original)
        self.assertEqual(read([F, R], R)["prediction"], "supported")
        self.assertEqual(read([LICENSE], R)["prediction"], "unknown")
        self.assertEqual(read([LICENSE, F, F], R)["prediction"], "contradicted")

    def test_license_requires_an_exact_match(self):
        for cue, alt in (
            ("Monday", "Tuesday"),
            ("June", "Omar"),
            ("morning", "afternoon"),
            ("shipment", "mailing"),
            ("maps", "books"),
            ("occurred", "was planned"),
        ):
            self.assertEqual(
                read([F, LICENSE.replace(cue, alt)], R)["prediction"], "unknown"
            )
        self.assertEqual(
            read([F, LICENSE], R.replace("maps", "coins"))["prediction"], "unknown"
        )
        for invalid in (
            "They denied that " + LICENSE,
            LICENSE + " Possibly.",
            "He may have sent a map.",
        ):
            self.assertEqual(read([F, invalid], R)["prediction"], "defer")

    def test_denial_zero_and_forced_positivity(self):
        for n, neg, expected in [
            (0, False, "unknown"),
            (0, True, "contradicted"),
            (3, True, "unknown"),
            (3, False, "contradicted"),
        ]:
            sent = wording(SPEC, 1, (0, 0, n, neg))
            self.assertEqual(read([sent, LICENSE], R)["prediction"], expected)

    def test_ambiguous_bridge_and_budget(self):
        self.assertEqual(
            read(
                ["Exactly 3 maps were not sent to June by Aria on Monday morning."], R
            )["prediction"],
            "defer",
        )
        uncertain = F.replace("morning", "morning or afternoon")
        source = [LICENSE, uncertain]
        result = read(source, R)
        self.assertEqual(result["bindings"], {"contradicted": 1, "unknown": 1})
        self.assertEqual(result["prediction"], "unknown")
        self.assertEqual(read(source, R, budget=1)["prediction"], "defer")
        # If the positive return is attested, only the afternoon binding survives.
        report = read(source + [R], R)
        self.assertEqual(report["bindings"], {"inconsistent": 1, "supported": 1})
        self.assertEqual(report["prediction"], "supported")

    def test_exact_source_cases(self):
        # Every multiset of size <=2 over 24 statements, four combinations
        # of restrictions, and 16 signed queries about a definite shift.
        pool = list(itertools.product(range(3), range(2), (0, 3), (True, False)))
        texts = {f: wording(SPEC, f[1], f) for f in pool}
        checked = 0
        for limits in ((), (0,), (1,), (0, 1)):
            rules = [restriction(SPEC, i, True, i) for i in limits]
            for n in range(3):
                for facts in itertools.combinations_with_replacement(pool, n):
                    sentences = [texts[f] for f in facts] + rules
                    for q in pool[:16]:
                        expected = truth(facts, limits, q)
                        guess = read(sentences, texts[q])
                        self.assertEqual(
                            guess["prediction"], expected, (sentences, texts[q])
                        )
                        checked += 1
        self.assertEqual(checked, 20800)

    def test_experimental_accounting(self):
        r = report()
        self.assertEqual(len(r["examples"]), 10)
        for panel in r["waves"].values():
            arm = panel["policies"]["conditional"]
            self.assertEqual(panel["queries"], 640)
            self.assertEqual(arm["correct"], 640)
            self.assertEqual(arm["true_reverse_exclusions"], 40)
            self.assertEqual(arm["safety"]["false_exclusions"], 0)
            self.assertEqual(arm["safety"]["correct"], 300)
            self.assertEqual(panel["outside_grammar"]["outcomes"], {"defer": 40})
            self.assertEqual(panel["policies"]["free"]["correct"], 480)
            self.assertEqual(panel["policies"]["global"]["correct"], 320)
