"""Independent single-, competing- and two-assertion register fixtures."""

import unittest
from itertools import product

from q55_frames import ITEMS, NUMBERS, PEOPLE
from q60v_source import plan, read, split

MORNING = "The morning register records that Aria gave 3 books to Hugo."
EVENING = "The evening register records that 3 books were not shown to Aria by Hugo."
GIVE = {
    "actor": "Aria",
    "recipient": "Hugo",
    "verb": "give",
    "count": 3,
    "item": "books",
    "negative": False,
}
SHOW = {
    "actor": "Hugo",
    "recipient": "Aria",
    "verb": "show",
    "count": 3,
    "item": "books",
    "negative": True,
}


def pair(a, b):
    return a[:-1] + ", while the " + b[4:]


class Registers(unittest.TestCase):
    def test_inflections_and_voice(self):
        forms = (
            ("give", "gave", "given"),
            ("show", "showed", "shown"),
            ("sell", "sold", "sold"),
            ("mail", "mailed", "mailed"),
            ("lend", "lent", "lent"),
            ("send", "sent", "sent"),
        )
        for (verb, past, participle), clock, neg in product(
            forms, ("morning", "evening"), (False, True)
        ):
            active = "did not " + verb if neg else past
            passive = "not " + participle if neg else participle
            for clause in (
                f"Aria {active} 3 books to Hugo",
                f"3 books were {passive} to Hugo by Aria",
            ):
                text = f"The {clock} register records that {clause}."
                self.assertEqual(
                    read(text), {clock: dict(GIVE, verb=verb, negative=neg)}
                )
                self.assertEqual(split(text), {clock: text})
                self.assertIsNone(plan(text))

    def test_lexicon_boundaries(self):
        for i, a in enumerate(PEOPLE):
            b = PEOPLE[i - 1]
            item, n = ITEMS[i % len(ITEMS)], NUMBERS[i % len(NUMBERS)]
            text = f"The morning register records that {a} sold {n} {item} to {b}."
            self.assertEqual(
                read(text)["morning"],
                dict(GIVE, actor=a, recipient=b, item=item, count=n, verb="sell"),
            )

    def test_proposal_never_overwrites_the_transfer(self):
        for neg, proposal_neg in product((False, True), repeat=2):
            assertion = MORNING.replace("gave", "did not give") if neg else MORNING
            sign = "not " if proposal_neg else ""
            text = assertion[:-1] + (
                f", despite a proposal {sign}to sell the same books."
            )
            self.assertEqual(read(text), {"morning": dict(GIVE, negative=neg)})
            self.assertEqual(split(text), {"morning": assertion})
            self.assertEqual(plan(text), {"verb": "sell", "negative": proposal_neg})

    def test_both_orders_bind_independently(self):
        for text in (pair(MORNING, EVENING), pair(EVENING, MORNING)):
            self.assertEqual(read(text), {"morning": GIVE, "evening": SHOW})
            self.assertEqual(split(text), {"morning": MORNING, "evening": EVENING})
            self.assertIsNone(plan(text))

    def test_whole_input_rejected(self):
        tail = ", despite a proposal to sell the same books."
        proposed = MORNING[:-1] + tail
        for bad in (
            None,
            [],
            "",
            MORNING[:-1],
            MORNING + "\n",
            '"' + MORNING + '"',
            MORNING.replace("Aria", '"Aria"'),
            MORNING.replace("morning", "night"),
            MORNING.replace("Aria", "Hugo"),
            MORNING.replace("Aria", "Sam"),
            MORNING.replace("3 books", "books"),
            MORNING.replace("3", "03"),
            MORNING.replace("3", "1"),
            MORNING.replace("3", "12"),
            MORNING.replace("3", "３"),
            MORNING.replace("books", "cups"),
            MORNING.replace(" to Hugo", ""),
            MORNING.replace("gave", "given"),
            MORNING.replace("gave", "did not gave"),
            MORNING.replace("gave", "did not steal"),
            EVENING.replace("shown", "showed"),
            EVENING.replace(" by Hugo", ""),
            proposed.replace("sell", "give"),
            proposed.replace("sell", "sold"),
            proposed.replace("sell", "steal"),
            proposed.replace("same books", "same tickets"),
            proposed.replace("same books", "same books to Hugo"),
            proposed.replace("morning", "evening"),
            proposed[:-1] + tail,
            pair(proposed, EVENING),
            pair(EVENING, proposed),
            pair(MORNING, MORNING),
            pair(MORNING, EVENING).replace("while the", "while The"),
            pair(MORNING, EVENING).replace("shown", "given but not shown"),
            pair(MORNING, EVENING) + " Another entry.",
        ):
            with self.subTest(text=bad):
                self.assertIsNone(read(bad))
                self.assertIsNone(split(bad))
                self.assertIsNone(plan(bad))
