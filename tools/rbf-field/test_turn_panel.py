"""Audit the frozen cases, including actor direction in all four new constructions."""

import hashlib
import json
import re
import unittest
from collections import Counter
from pathlib import Path

from nexus_panel import PART, SPELL, signature
from q55_frames import PAST, PEOPLE
from turn_panel import EXTRA, check, generate

EXPECTED = "ed5ddf70b40fb945eafd71a03d43f94cd3ef638a9df8951b19d9b1c77f16e270"


class TurnPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[2]
        directory = root / "papers/data/rbf-field/turn"
        if not (directory / "panel.json").exists():
            directory = root / "turnrun"
        cls.data = (directory / "panel.json").read_bytes()
        cls.rows = json.loads(cls.data)
        cls.audit = json.loads((directory / "audit.json").read_text())

    def test_inventory(self):
        self.assertEqual(hashlib.sha256(self.data).hexdigest(), EXPECTED)
        self.assertEqual(self.audit["sha256"], EXPECTED)
        self.assertFalse(any(self.audit["overlap"].values()))
        check(self.rows)
        keys = {signature(r["gold"]) for r in self.rows}
        self.assertTrue(keys.isdisjoint(signature(r["gold"]) for r in generate(keys)))

    def test_balanced_disjoint_splits(self):
        first, second = self.rows[:256:8], self.rows[256::8]
        self.assertTrue(
            {r["group"] for r in first}.isdisjoint(r["group"] for r in second)
        )
        for k in ("verb", "item", "count", "negative"):
            self.assertEqual(
                Counter(r["gold"][k] for r in first),
                Counter(r["gold"][k] for r in second),
            )
        for split in (first, second):
            counts = Counter(t for r in split for t in r["group"].split("/"))
            self.assertEqual(counts, Counter({person: 4 for person in PEOPLE}))
            self.assertEqual(sum(r["gold"]["negative"] for r in split), 16)
            self.assertEqual(sum(bool(re.search(r"\d", r["text"])) for r in split), 16)

    def test_held_transfer_roles_and_scope(self):
        for r in self.rows[256:]:
            text, g = r["text"], r["gold"]
            names = [t for t in re.findall(r"\w+", text) if t in PEOPLE]
            a, b = g["actor"], g["recipient"]
            self.assertEqual(names, [a, b] if r["position"] == 1 else [b, a])
            self.assertEqual(sum(t in text.lower() for t in EXTRA), 1)
            n = g["count"]
            noun = rf"(?:{n}|{SPELL[n - 2]}) {g['item']}"
            if r["voice"] == 1:
                verb = "did not " + g["verb"] if g["negative"] else PAST[g["verb"]]
                phrase = (
                    f"{a} {verb} {b}"
                    if r["position"] == 1
                    else f"{b} was the person to whom {a} {verb}"
                )
                self.assertRegex(text, rf", {phrase} {noun}\.$")
            else:
                self.assertTrue(text.startswith("The note confirms that "))
                verb = ("not " if g["negative"] else "") + PART[g["verb"]]
                pp = f"by {a} to {b}" if r["position"] == 1 else f"to {b} by {a}"
                self.assertRegex(text, rf", {noun} were {verb} {pp}\.$")

    def test_label_tampering(self):
        for key, value in (
            ("role", -1),
            ("position", -1),
            ("voice", -1),
            ("group", "wrong"),
        ):
            rows = self.rows.copy()
            rows[0] = {**rows[0], key: value}
            with self.assertRaises(ValueError):
                check(rows)
