"""Independent checks of Q59's controlled transfer grammar and frozen keys."""

import hashlib
import itertools
import json
import re
import unittest
from collections import Counter
from pathlib import Path

from nexus_panel import PART, SPELL, signature
from powers_panel import EXTRA
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q59_panel import check, generate

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "papers/data/rbf-field"
EXPECTED = "bcc5791c856a613db62e33183eff926c7963d6826d6d36d3071cd5a8094481cb"


class CleftTransfers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = PUBLIC / "q59"
        if not (folder / "panel.json").exists():
            folder = ROOT / "q59run"
        cls.raw = (folder / "panel.json").read_bytes()
        cls.rows = json.loads(cls.raw)
        cls.audit = json.loads((folder / "audit.json").read_text())

    def test_inventory(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), EXPECTED)
        self.assertEqual(self.audit["sha256"], EXPECTED)
        self.assertFalse(any(self.audit["overlap"].values()))
        check(self.rows)
        keys = {signature(r["gold"]) for r in self.rows}
        self.assertEqual(len(keys), 32)
        for folder in ("turn", "turn/relative"):
            old = json.loads((PUBLIC / folder / "panel.json").read_text())
            self.assertTrue(keys.isdisjoint(signature(r["gold"]) for r in old))
        previous = {signature(r["gold"])[:2] for r in old}
        self.assertTrue(previous.isdisjoint(k[:2] for k in keys))
        self.assertTrue(
            keys.isdisjoint(signature(r["gold"]) for r in generate(keys, previous))
        )

    def test_balance(self):
        for field, choices in (("count", NUMBERS), ("verb", PAST), ("item", ITEMS)):
            dist = Counter(r["gold"][field] for r in self.rows[::8])
            self.assertEqual(set(dist), set(choices))
            self.assertLessEqual(max(dist.values()) - min(dist.values()), 1)
        for start in range(0, 256, 64):
            blocks = self.rows[start : start + 64 : 8]
            names = Counter(n for r in blocks for n in r["group"].split("/"))
            self.assertEqual(names, Counter(PEOPLE))
            self.assertEqual(
                Counter(t for r in blocks for t in EXTRA if t in r["text"].lower()),
                Counter(EXTRA),
            )
            self.assertEqual(sum(r["gold"]["negative"] for r in blocks), 4)
            self.assertEqual(sum(bool(re.search(r"\d", r["text"])) for r in blocks), 4)
        for start in range(0, 256, 8):
            block = self.rows[start : start + 8]
            self.assertEqual(
                [(r["role"], r["voice"], r["position"]) for r in block],
                list(itertools.product((1, -1), repeat=3)),
            )
            for r, s in zip(block[:4], block[4:], strict=True):
                f = r["gold"]
                a, b = f["actor"], f["recipient"]
                self.assertEqual(s["gold"], dict(f, actor=b, recipient=a))
                replaced = re.sub(
                    r"\w+",
                    lambda m, swaps={a: b, b: a}: swaps.get(m[0], m[0]),
                    r["text"],
                )
                self.assertEqual(replaced, s["text"])

    def test_argument_binding(self):
        for r in self.rows:
            f = r["gold"]
            a, b, v = f["actor"], f["recipient"], f["verb"]
            action = "did not " + v if f["negative"] else PAST[v]
            passive = ("not " if f["negative"] else "") + PART[v]
            obj = rf"(?:{f['count']}|{SPELL[f['count'] - 2]}) {f['item']}"
            forms = {
                (1, 1): rf"{a} who {action} {obj} to {b}",
                (1, -1): rf"{b} that {a} {action} {obj} to",
                (-1, 1): rf"{a} by whom {obj} were {passive} to {b}",
                (-1, -1): rf"{b} to whom {obj} were {passive} by {a}",
            }
            form = forms[r["voice"], r["position"]]
            self.assertRegex(r["text"], rf"^[^,]+, it was {form}\.$")

    def test_bad_labels(self):
        for value in (
            {"role": -1},
            {"position": -1},
            {"voice": -1},
            {"text": self.rows[4]["text"]},
        ):
            bad = self.rows.copy()
            bad[0] = {**bad[0], **value}
            with self.assertRaises(ValueError):
                check(bad)
