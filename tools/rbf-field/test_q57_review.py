"""Hand-authored scope challenge, independent of the Q57 panel generator.

Each row supplies complete source lines and a query in the public read()
interface. These are regression cases, not independent statistical trials.
"""

import unittest

from q57_ledger import read

GIFT = "Exactly 17 tickets were given to Tomas by Lena on Tuesday morning."
LIMIT = (
    "On Tuesday morning, there was at most one gift of tickets between Tomas and Lena."
)
BACK = "On Tuesday morning, Tomas gave exactly 2 tickets to Lena."
DENIAL = (
    "It is false that exactly 2 tickets were given to Lena by Tomas on Tuesday morning."
)
RETURN = "On Tuesday afternoon, Tomas gave exactly 2 tickets to Lena."
LATER_LIMIT = "No more than one gift of tickets between Lena and Tomas occurred on Tuesday afternoon."
MAYBE = "On Tuesday morning or afternoon, Lena gave exactly 17 tickets to Tomas."

CASES = (
    ("reverse count differs", [GIFT, LIMIT], BACK, "contradicted"),
    ("negative reverse query", [LIMIT, GIFT], DENIAL, "supported"),
    ("source conflict", [BACK, LIMIT, GIFT], DENIAL, "inconsistent"),
    ("same clock, no uniqueness", [GIFT, GIFT], BACK, "unknown"),
    (
        "same clock, reciprocity allowed",
        [
            GIFT,
            "More than one gift of tickets between Lena and Tomas was possible on Tuesday morning.",
            BACK,
        ],
        BACK,
        "supported",
    ),
    (
        "plan is not proof",
        [
            "No more than one gift of tickets between Tomas and Lena was planned on Tuesday morning.",
            GIFT,
        ],
        BACK,
        "unknown",
    ),
    (
        "excluded count permits zero",
        ["On Tuesday morning, Lena did not give exactly 17 tickets to Tomas.", LIMIT],
        BACK,
        "unknown",
    ),
    (
        "excluded zero forces positivity",
        [
            "It is false that exactly 0 tickets were given to Tomas by Lena on Tuesday morning.",
            LIMIT,
        ],
        BACK,
        "contradicted",
    ),
    (
        "negation of an exact reported total",
        [GIFT],
        "On Tuesday morning, Lena did not give exactly 17 tickets to Tomas.",
        "contradicted",
    ),
    (
        "different shifts permit return",
        [GIFT, LIMIT, LATER_LIMIT, RETURN],
        RETURN,
        "supported",
    ),
    ("wrong shift cannot license", [GIFT, LATER_LIMIT], BACK, "unknown"),
    (
        "other verb",
        [
            "No more than one sale of tickets between Tomas and Lena occurred on Tuesday morning.",
            GIFT,
        ],
        BACK,
        "unknown",
    ),
    (
        "other participant",
        [GIFT, LIMIT],
        "On Tuesday morning, Tomas gave exactly 2 tickets to Lara.",
        "unknown",
    ),
    ("no match", [], DENIAL, "unknown"),
    ("unresolved shift", [MAYBE, LIMIT, LATER_LIMIT], BACK, "unknown"),
    (
        "afternoon impossible so morning binds",
        [MAYBE, LIMIT, LATER_LIMIT, RETURN],
        BACK,
        "contradicted",
    ),
    (
        "neither binding feasible",
        [LATER_LIMIT, MAYBE, RETURN, LIMIT, BACK],
        DENIAL,
        "inconsistent",
    ),
    (
        "quoted rule",
        [GIFT, 'The memo incorrectly stated "' + LIMIT + '"'],
        BACK,
        "defer",
    ),
    (
        "unsupported modal",
        [
            GIFT,
            "There may have been one gift of tickets between Lena and Tomas on Tuesday morning.",
        ],
        BACK,
        "defer",
    ),
    (
        "ambiguous target",
        [GIFT, LIMIT, LATER_LIMIT],
        "On Tuesday morning or afternoon, Tomas gave exactly 2 tickets to Lena.",
        "defer",
    ),
)


class ScopeChallenge(unittest.TestCase):
    def test_handwritten_cases(self):
        for name, lines, query, expected in CASES:
            with self.subTest(name=name):
                self.assertEqual(read(lines, query)["prediction"], expected)

    def test_no_order_shortcut(self):
        for name, lines, query, expected in CASES:
            with self.subTest(name=name):
                self.assertEqual(read(lines[::-1], query)["prediction"], expected)


if __name__ == "__main__":
    unittest.main()
