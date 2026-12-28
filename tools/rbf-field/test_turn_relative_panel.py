"""Verify the published recipient-first stress test without any model scores."""

import hashlib
import itertools
import json
import re
import unittest
from collections import Counter
from pathlib import Path

from nexus_panel import PART, SPELL, signature
from powers_panel import EXTRA
from q55_frames import PAST, PEOPLE
from turn_relative_panel import check, generate

EXPECTED = "5b937d0c0b1bd386af09bb1df329ff71e20fa991c9c965d9a0b7ae01fa53d78c"


class RelativeTransfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[2]
        directory = root / "papers/data/rbf-field/turn/relative"
        if not (directory / "panel.json").exists():
            directory = root / "nextturn"
        cls.data = (directory / "panel.json").read_bytes()
        cls.rows = json.loads(cls.data)
        cls.audit = json.loads((directory / "audit.json").read_text())

    def test_frozen_inventory(self):
        self.assertEqual(hashlib.sha256(self.data).hexdigest(), EXPECTED)
        self.assertEqual(self.audit["sha256"], EXPECTED)
        self.assertFalse(any(self.audit["overlap"].values()))
        check(self.rows)
        keys = {signature(r["gold"]) for r in self.rows}
        self.assertTrue(keys.isdisjoint(signature(r["gold"]) for r in generate(keys)))

    def test_balance_and_order(self):
        order = list(itertools.product((1, -1), repeat=3))
        for start in range(0, 256, 64):
            rows = self.rows[start : start + 64]
            cases = rows[::8]
            names = [person for r in cases for person in r["group"].split("/")]
            self.assertEqual(Counter(names), Counter(PEOPLE))
            times = [t for r in cases for t in EXTRA if t in r["text"].lower()]
            self.assertEqual(Counter(times), Counter(EXTRA))
            labels = [(r["role"], r["voice"], r["position"]) for r in rows]
            self.assertEqual(labels, order * 8)
            self.assertEqual(sum(r["gold"]["negative"] for r in cases), 4)
            self.assertEqual(sum(bool(re.search(r"\d", r["text"])) for r in cases), 4)
            self.assertEqual(sum("to whom" in r["text"] for r in rows), 16)

    def test_transfer_and_negation(self):
        for j, r in enumerate(self.rows):
            f, text = r["gold"], r["text"]
            a, b = f["actor"], f["recipient"]
            names = [t for t in re.findall(r"\w+", text) if t in PEOPLE]
            self.assertEqual(names, [a, b] if r["position"] == 1 else [b, a])
            n = f["count"]
            noun = rf"(?:{n}|(?i:{SPELL[n - 2]})) {f['item']}"
            v = f["verb"]
            if r["voice"] == -1:
                action = ("not " if f["negative"] else "") + PART[v]
                phrase = f"by {a} to {b}" if r["position"] == 1 else f"to {b} by {a}"
                self.assertRegex(text, rf"{noun} were {action} {phrase}")
                continue
            action = "did not " + v if f["negative"] else PAST[v]
            if r["position"] == 1:
                obj = rf"{b} {noun}" if j // 64 % 2 else rf"{noun} to {b}"
                self.assertRegex(text, rf"{a} {action} {obj}")
                continue
            self.assertNotIn("was the one to whom", text)
            clause = rf"to whom {a} {action} {noun}"
            if j < 128:
                self.assertRegex(text, rf", it was {b} {clause}\.$")
            else:
                self.assertRegex(text, rf"^{b} is the person {clause} ")

    def test_reject_probe_and_bad_labels(self):
        for change in (
            {"position": 1},
            {"voice": -1},
            {"role": -1},
            {"text": "Omar was the one to whom Cleo mailed 9 photos."},
        ):
            rows = self.rows.copy()
            rows[1] = {**rows[1], **change}
            with self.assertRaises(ValueError):
                check(rows)
