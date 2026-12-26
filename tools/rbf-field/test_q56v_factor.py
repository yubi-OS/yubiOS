"""Fixture invariants checked without a selector, embeddings or results."""

import json
import re
import unittest
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from q55_frames import FIELDS, ITEMS, NUMBERS, PAST, PEOPLE, challenge
from q56v_factor import rows

HERE = Path(__file__).resolve().parent


def signature(row):
    names = sorted((row["actor"], row["recipient"]))
    return (*names, row["verb"], row["count"], row["item"])


class FactorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = rows()
        cls.groups = defaultdict(list)
        for r in cls.panel:
            cls.groups[r["group"]].append(r)
        cls.events = [quartet[0] for quartet in cls.groups.values()]

    def test_complete_blocks(self):
        self.assertEqual(rows(), self.panel)
        self.assertEqual(len(self.panel), 256)
        for key in ("id", "text"):
            self.assertEqual(len({r[key] for r in self.panel}), 256)
        self.assertEqual(set(self.groups), set(range(64)))
        orders = ("actor_first", "recipient_first")
        cells = set(product(("active", "passive"), orders))
        for block in self.groups.values():
            self.assertEqual({(r["voice"], r["order"]) for r in block}, cells)
            self.assertEqual(len({tuple(r[k] for k in FIELDS) for r in block}), 1)
            for voice in ("active", "passive"):
                a, b = [r["text"].lower() for r in block if r["voice"] == voice]
                self.assertCountEqual(re.findall(r"\w+", a), re.findall(r"\w+", b))

    def test_balanced_design(self):
        expected = {frozenset(p) for p in product(PEOPLE[:8], PEOPLE[8:])}
        observed = {frozenset((r["actor"], r["recipient"])) for r in self.events}
        self.assertEqual(observed, expected)
        for role, polarity in product(("actor", "recipient"), (True, False)):
            counts = Counter(r[role] for r in self.events if r["negative"] == polarity)
            self.assertEqual(counts, dict.fromkeys(PEOPLE, 2))
        for key, choices in (("verb", PAST), ("count", NUMBERS), ("item", ITEMS)):
            counts = Counter(r[key] for r in self.events)
            self.assertEqual(set(counts), set(choices))
            self.assertLessEqual(max(counts.values()) - min(counts.values()), 1)
        self.assertEqual(
            sum(bool(re.search(r"\d", r["text"])) for r in self.events), 32
        )

    def test_read_back_labels(self):
        words = [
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
        participles = {**PAST, "give": "given", "show": "shown"}
        for r in self.panel:
            with self.subTest(row=r["id"]):
                a, b, s = r["actor"], r["recipient"], r["text"]
                names = [w for w in re.findall(r"\w+", s) if w in PEOPLE]
                expected = [a, b] if r["order"] == "actor_first" else [b, a]
                self.assertEqual(names, expected)
                self.assertIn(f"to {b.lower()}", s.lower())
                self.assertEqual(" not " in s, r["negative"])
                self.assertEqual(" were " in s, r["voice"] == "passive")
                if " were " in s:
                    self.assertIn(f" by {a} ", s)
                    verb = participles[r["verb"]]
                    self.assertRegex(s, rf" were (?:not )?{verb} (?:by|to) ")
                else:
                    verb = r["verb"] if r["negative"] else PAST[r["verb"]]
                    self.assertRegex(s, rf"\b{a} (?:did not )?{verb} ")
                number = r["count"]
                noun = r["item"]
                self.assertRegex(
                    s.lower(), rf"\b({words[number - 2]}|{number}) {noun} "
                )

    def test_unseen_events(self):
        prior = challenge()
        for name in ("q55_phrases", "q55b_blind", "q56_blind", "q56v_blind"):
            prior += json.loads((HERE / f"{name}.json").read_text(encoding="utf-8"))
        used = {signature(r) for r in prior}
        self.assertTrue(used.isdisjoint(signature(r) for r in self.events))
        past_texts = {r["text"].casefold() for r in prior}
        self.assertTrue(past_texts.isdisjoint(r["text"].casefold() for r in self.panel))


if __name__ == "__main__":
    unittest.main()
