"""Independent fixture audit. No selector, vector cache or prediction input."""

import itertools
import json
import re
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from q55_frames import FIELDS, ITEMS, NUMBERS, PAST, PEOPLE, challenge
from q55_variants import WORDS, examples
from q55b_reference import blind, corrected, training
from q56_reference import references

HERE = Path(__file__).resolve().parent
NAME = re.compile(r"\b(?:" + "|".join(PEOPLE) + r")\b")


def fixture(name):
    return json.loads((HERE / (name + ".json")).read_text(encoding="utf-8"))


ROWS = fixture("q56v_blind")


def event(r):
    """Exclude even reversed or negated variants of an old transfer."""
    return frozenset((r["actor"], r["recipient"])), r["verb"], r["item"], r["count"]


def anonymize(text):
    # Also catches every Q56 supplemental swap calculated from q56_blind.
    return NAME.sub("PERSON", text).casefold().strip()


class ValidationPanel(unittest.TestCase):
    def test_disjoint_prompts_and_events(self):
        old = (
            challenge()
            + corrected()
            + blind()
            + fixture("q55_phrases")
            + fixture("q56_blind")
        )
        known = (
            {r["text"] for r in old}
            | set(training())
            | set(references())
            | set(examples())
        )
        known.update(
            r[k]
            for r in fixture("q55_open")
            for k in ("claim", "support", "conflict", "missing")
        )
        self.assertTrue({event(r) for r in ROWS}.isdisjoint(event(r) for r in old))
        texts = {anonymize(r["text"]) for r in ROWS}
        self.assertEqual(len(texts), 64)
        self.assertTrue(texts.isdisjoint(map(anonymize, known)))
        self.assertEqual(len({r["text"].casefold() for r in ROWS}), 96)
        self.assertEqual(len({r["id"] for r in ROWS}), 96)

    def test_exact_counterparts(self):
        groups = defaultdict(list)
        for r in ROWS:
            groups[event(r)[0]].append(r)
        self.assertEqual(
            set(groups),
            {frozenset(p) for p in itertools.product(PEOPLE[:8], PEOPLE[8:])},
        )
        self.assertEqual(Counter(map(len, groups.values())), {1: 32, 2: 32})
        for group in groups.values():
            if len(group) == 2:
                r, s = group
                a, b = r["actor"], r["recipient"]
                swapped = NAME.sub(lambda m, names={a: b, b: a}: names[m[0]], r["text"])
                self.assertEqual(
                    s, {**r, "id": s["id"], "text": swapped, "actor": b, "recipient": a}
                )

    def test_balance(self):
        self.assertEqual(len(ROWS), 96)
        self.assertEqual({r["count"] for r in ROWS}, set(NUMBERS))
        self.assertEqual({r["item"] for r in ROWS}, set(ITEMS))
        self.assertEqual(sum(bool(re.search(r"\d", r["text"])) for r in ROWS), 48)
        bins = Counter(
            (r["verb"], r["negative"], NAME.findall(r["text"])[0] == r["actor"])
            for r in ROWS
        )
        self.assertEqual(
            bins, {k: 4 for k in itertools.product(PAST, [False, True], [False, True])}
        )
        for key in ("actor", "recipient"):
            self.assertEqual(
                Counter((r[key], r["negative"]) for r in ROWS),
                {k: 3 for k in itertools.product(PEOPLE, [True, False])},
            )

    def test_independently_read_slots(self):
        # This small audit parser is specific to the authored clauses and
        # is never part of SSM training, decoding or scoring.
        forms = {v: v for v in PAST}
        forms.update({past: v for v, past in PAST.items()})
        forms.update(given="give", shown="show")
        numbers = dict(zip(WORDS, NUMBERS, strict=True))
        for r in ROWS:
            with self.subTest(row=r["id"]):
                self.assertEqual(set(r), {"id", "text", *FIELDS})
                self.assertIs(type(r["negative"]), bool)
                self.assertIs(type(r["count"]), int)
                text = r["text"]
                self.assertTrue(text.endswith("."))
                a, b = NAME.findall(text)
                # Both 'by X to Y' and 'to Y by X' occur. A fronted indirect
                # object or relative clause can name Y first in active voice.
                if (
                    f"by {b}" in text
                    or re.search(r"\bto whom\b", text)
                    or text.startswith((f"To {a}", f"It was to {a}"))
                ):
                    a, b = b, a
                self.assertEqual((a, b), (r["actor"], r["recipient"]))
                tokens = re.findall(r"\w+", text.casefold())
                self.assertEqual([forms[w] for w in tokens if w in forms], [r["verb"]])
                self.assertEqual([w for w in tokens if w in ITEMS], [r["item"]])
                values = [
                    int(w) if w.isdecimal() else numbers[w]
                    for w in tokens
                    if w.isdecimal() or w in numbers
                ]
                self.assertEqual(values, [r["count"]])
                self.assertEqual(
                    bool(re.search(r"\b(?:never|not)\b|n't\b", text.lower())),
                    r["negative"],
                )
