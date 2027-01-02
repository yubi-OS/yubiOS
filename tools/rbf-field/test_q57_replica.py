"""Validate the held-out Q57 language independently of rankings."""

import json
import re
import unittest
from itertools import product
from pathlib import Path

from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q57_replica import render, stress

HERE = Path(__file__).resolve().parent
VOICES = ("active", "passive")
ORDERS = ("actor_first", "recipient_first")
SPELLED = [
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
]


def tiles(f):
    for voice, order, variant in product(VOICES, ORDERS, range(4)):
        yield voice, order, render(f, voice, order, variant)


class ReplicaTests(unittest.TestCase):
    def test_read_back(self):
        seen = set()
        for v, n, neg in product(PAST, NUMBERS, (False, True)):
            item = ITEMS[n - 2]
            f = {
                "actor": "Iris",
                "recipient": "Kai",
                "verb": v,
                "count": n,
                "item": item,
                "negative": neg,
            }
            for voice, order, text in tiles(f):
                self.assertNotIn(text, seen)
                seen.add(text)
                tokens = re.findall(r"\w+", text)
                names = [w for w in tokens if w in PEOPLE]
                self.assertEqual(
                    names,
                    ["Iris", "Kai"] if order == "actor_first" else ["Kai", "Iris"],
                )
                self.assertEqual(tokens.count("not"), int(neg))
                self.assertIn("exactly", text.lower())
                self.assertRegex(
                    text.lower(), rf"exactly ({n}|{SPELLED[n - 2]}) {item}\b"
                )
                if voice == "passive":
                    part = {"give": "given", "show": "shown"}.get(v, PAST[v])
                    self.assertRegex(text, rf" (was|were) {part} ")
                    self.assertRegex(text, r" by Iris\b")
                    self.assertNotIn("were not", text)
                    self.assertNotIn("was not", text)
                else:
                    self.assertNotIn("by", tokens)
                    self.assertRegex(text, rf"\bIris (did not {v}|{PAST[v]}) ")
        self.assertEqual(len(seen), 1920)

    def test_no_historical_duplicates(self):
        for name in ("q55_phrases", "q55b_blind", "q56_blind", "q56v_blind"):
            for f in json.loads((HERE / f"{name}.json").read_text()):
                self.assertNotIn(
                    f["text"].casefold(), {s.casefold() for _, _, s in tiles(f)}
                )

    def test_no_hidden_metadata(self):
        f = {
            "actor": "Aria",
            "recipient": "June",
            "verb": "give",
            "count": 3,
            "item": "maps",
            "negative": True,
        }
        self.assertEqual(
            list(tiles(f)),
            list(tiles(dict(f, family="recurrence", event=37, scope="morning"))),
        )
        for args in (
            ("wrong", ORDERS[0], 0),
            (VOICES[0], "wrong", 0),
            (VOICES[0], ORDERS[0], 4),
        ):
            with self.assertRaises(ValueError):
                render(f, *args)

    def test_open_reports(self):
        panel = stress()
        self.assertEqual(len(set(panel)), 24)
        verbs = set(PAST) | set(PAST.values()) | {"given", "shown"}
        for i, text in enumerate(panel):
            tokens = set(re.findall(r"\w+", text))
            self.assertEqual(len(tokens.intersection(PEOPLE)), 0 if i < 12 else 2)
            self.assertEqual(bool(tokens.intersection(verbs)), i < 12)


if __name__ == "__main__":
    unittest.main()
