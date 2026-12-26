"""Audit the authored Q56 holdout without running any model.

The matched pairs change only the names in a sentence. The generator and
selector must still see one observation at a time. These checks use labels
and text strictly for validation, never for inference.
"""

import json
import re
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from q55_frames import FIELDS, ITEMS, NUMBERS, PAST, PEOPLE, challenge
from q55_variants import WORDS, examples
from q55b_reference import blind, corrected, training

HERE = Path(__file__).resolve().parent
ROWS = json.loads((HERE / "q56_blind.json").read_text(encoding="utf-8"))


def signature(row):
    """Disallow reusing a previous directed event even with flipped polarity."""
    return tuple(row[k] for k in FIELDS if k != "negative")


class Q56BlindTests(unittest.TestCase):
    def test_inventory_and_scope(self):
        self.assertEqual(len(ROWS), 96)
        self.assertEqual(len({r["id"] for r in ROWS}), 96)
        self.assertEqual(len({signature(r) for r in ROWS}), 96)
        for r in ROWS:
            self.assertEqual(set(r), {"id", "text", *FIELDS})
            self.assertIs(type(r["negative"]), bool)
            self.assertIs(type(r["count"]), int)
            self.assertTrue(r["text"].endswith("."))
        self.assertEqual({r["count"] for r in ROWS}, set(NUMBERS))
        self.assertEqual({r["item"] for r in ROWS}, set(ITEMS))
        self.assertEqual(sum(bool(re.search(r"\d", r["text"])) for r in ROWS), 48)

    def test_balanced_cross_group_roles(self):
        groups = defaultdict(list)
        balance = Counter()
        for r in ROWS:
            a, b = r["actor"], r["recipient"]
            groups[frozenset((a, b))].append(r)
            first = r["text"].index(a) < r["text"].index(b)
            balance[r["verb"], r["negative"], first] += 1
        self.assertEqual(
            set(groups), {frozenset((a, b)) for a in PEOPLE[:8] for b in PEOPLE[8:]}
        )
        self.assertEqual(Counter(map(len, groups.values())), {1: 32, 2: 32})
        for role in ("actor", "recipient"):
            for sign in (True, False):
                counts = Counter(r[role] for r in ROWS if r["negative"] == sign)
                self.assertEqual(counts, {name: 3 for name in PEOPLE})
        for v in PAST:
            for sign in (True, False):
                for first in (True, False):
                    self.assertEqual(balance[v, sign, first], 4)
        for group in groups.values():
            if len(group) == 2:
                left, right = group
                a, b = left["actor"], left["recipient"]
                self.assertEqual((right["actor"], right["recipient"]), (b, a))
                for k in ("verb", "count", "item", "negative"):
                    self.assertEqual(left[k], right[k])
                swap = left["text"].replace(a, "@").replace(b, a).replace("@", b)
                self.assertEqual(swap, right["text"])

    def test_text_matches_frame(self):
        forms = {**{v: v for v in PAST}, **{p: v for v, p in PAST.items()}}
        forms.update(given="give", shown="show")
        numbers = dict(zip(WORDS, NUMBERS, strict=True))
        for r in ROWS:
            with self.subTest(row=r["id"]):
                s = r["text"]
                words = re.findall(r"\w+", s)
                names = [w for w in words if w in PEOPLE]
                a, b = r["actor"], r["recipient"]
                self.assertCountEqual(names, [a, b])
                # In this fixture the recipient comes first in passives and
                # topicalized clauses. Check those constructions explicitly.
                recipient_first = bool(
                    re.search(rf"\bby {a}\b", s)
                    or re.match(
                        rf"(?:It was to |To |Of all the visitors, |The rumor about "
                        rf"|The story about |As for |In the interview with ){b}\b",
                        s,
                    )
                )
                self.assertEqual(names, [b, a] if recipient_first else [a, b])
                words = [w.lower() for w in words]
                counts = [
                    int(w) if w.isdecimal() else numbers[w]
                    for w in words
                    if w.isdecimal() or w in numbers
                ]
                self.assertEqual(counts, [r["count"]])
                self.assertEqual([w for w in words if w in ITEMS], [r["item"]])
                self.assertEqual([forms[w] for w in words if w in forms], [r["verb"]])
                self.assertEqual(
                    bool(re.search(r"\b(not|never|no point)\b|n't\b", s.lower())),
                    r["negative"],
                )

    def test_no_reused_prompts_or_facts(self):
        earlier = challenge() + corrected() + blind()
        earlier += json.loads((HERE / "q55_phrases.json").read_text(encoding="utf-8"))
        prose = json.loads((HERE / "q55_open.json").read_text(encoding="utf-8"))
        prior = set(training()) | set(examples()) | {r["text"] for r in earlier}
        prior.update(
            r[k] for r in prose for k in ("claim", "support", "conflict", "missing")
        )
        new = {r["text"].strip().casefold() for r in ROWS}
        self.assertEqual(len(new), 96)
        self.assertTrue(new.isdisjoint(t.strip().casefold() for t in prior))
        self.assertTrue(
            {signature(r) for r in ROWS}.isdisjoint(map(signature, earlier))
        )


if __name__ == "__main__":
    unittest.main()
