"""Training isolation, surface offsets and scope checks for Q61."""

import json
import unittest

import numpy as np
from q55_frames import PEOPLE
from q61_boundary import TOKEN, _samples, fit, receipt, spans


class Boundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = fit()

    def test_reproducible_reference(self):
        info = receipt(self.model)
        self.assertEqual(json.loads(json.dumps(info)), receipt(fit()))
        self.assertEqual(len(info["weights_sha256"]), 64)
        self.assertGreater(info["complete"], info["assertions"])
        self.assertGreater(info["windows"], info["complete"])
        count = 0
        for report, gold in _samples():
            names = set(TOKEN.findall(report)) & set(PEOPLE)
            self.assertTrue(names.issubset(PEOPLE[:8]) or names.issubset(PEOPLE[8:]))
            for a, b in gold:
                self.assertEqual(len(set(TOKEN.findall(report[a:b])) & names), 2)
            count += 1
        self.assertEqual(info["reports"], count)

    def test_literal_offsets_preserve_voice_and_order(self):
        active = "Nora gave  3 letters to Omar"
        passive = "7 stamps were not shown to Nora by Omar"
        dative = "Nora did not lend Omar 10 posters"
        recipient = "Omar was sent eight tickets by Nora"
        for a, b in [
            (active, passive),
            (passive, active),
            (dative, recipient),
            (recipient, dative),
        ]:
            text = f"📚 “{a}” and {b}."
            offsets = spans(self.model, text)
            self.assertEqual([text[i:j] for i, j in offsets], [a, b])
            self.assertLess(offsets[0][1], offsets[1][0])

    def test_nonassertion_scope_and_negative_action(self):
        main = "Milo did not mail 2 letters to Tess"
        for alt in (
            "The clerk proposed that Tess lent 3 coins to Milo",
            "They suggested that Tess sold 6 coins to Milo",
            "If Milo gave Tess four letters",
            "Tess might send 6 books to Milo",
        ):
            self.assertEqual(spans(self.model, alt), [])
            for text in (alt + "; then " + main + ".", main + "; then " + alt + "."):
                self.assertEqual(
                    [text[i:j] for i, j in spans(self.model, text)], [main]
                )

    def test_two_identical_mentions_are_separate(self):
        clause = "Milo showed 2 photos to Ravi"
        text = clause + " and " + clause + "."
        self.assertEqual(
            spans(self.model, text),
            [(0, len(clause)), (len(clause) + 5, len(text) - 1)],
        )

    def test_reject_partial_and_unbounded(self):
        for text in (
            "",
            None,
            " " * 4097,
            "Aria met Hugo.",
            "Hugo sent tickets to Aria.",
            "Aria sent 3 photos.",
            "Aria 6 coins to Hugo.",
            "Aria sent 8 to Hugo.",
        ):
            self.assertEqual(spans(self.model, text), [])

    def test_both_learned_heads_are_required(self):
        text = "Tess gave Aria 3 maps."
        self.assertEqual(spans(self.model, text), [(0, len(text) - 1)])
        for key in ("boundary", "scope"):
            disabled = {**self.model, key: np.zeros_like(self.model[key])}
            self.assertEqual(spans(disabled, text), [])


if __name__ == "__main__":
    unittest.main()
