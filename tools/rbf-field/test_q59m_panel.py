"""Q59 full run. Check paired edits and bindings without using decoder scores."""

import hashlib
import itertools
import json
import re
import unittest
from collections import Counter
from pathlib import Path

from nexus_panel import PART, SPELL, signature
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q59m_panel import TIMES, check

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "papers/data/rbf-field"
SHA = "ad8051932ae4f142f5300149cb84ee5af35b7d6d991de8651f2049942ba0dcec"


class MatchedTransfers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = PUBLIC / "q59/full"
        if not (folder / "panel.json").exists():
            folder = ROOT / "q59full"
        cls.raw = (folder / "panel.json").read_bytes()
        cls.rows = json.loads(cls.raw)
        cls.audit = json.loads((folder / "audit.json").read_text())

    def test_freshness(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), SHA)
        self.assertEqual(self.audit["sha256"], SHA)
        self.assertFalse(any(self.audit["overlap"].values()))
        check(self.rows)
        keys = {signature(r["gold"]) for r in self.rows}
        self.assertEqual(len(keys), 32)
        for folder in ("turn", "turn/relative", "q59"):
            old = json.loads((PUBLIC / folder / "panel.json").read_text())
            self.assertTrue(keys.isdisjoint(signature(r["gold"]) for r in old))
        previous = {signature(r["gold"])[:2] for r in old}
        self.assertTrue(previous.isdisjoint(k[:2] for k in keys))

    def test_balance(self):
        for field, choices in (("count", NUMBERS), ("verb", PAST), ("item", ITEMS)):
            dist = Counter(r["gold"][field] for r in self.rows[:256:16])
            self.assertEqual(
                dist, Counter(r["gold"][field] for r in self.rows[256::16])
            )
            self.assertEqual(set(dist), set(choices))
            self.assertLessEqual(max(dist.values()) - min(dist.values()), 1)
        for start in range(0, 512, 128):
            blocks = self.rows[start : start + 128 : 16]
            names = Counter(n for r in blocks for n in r["group"].split("/"))
            self.assertEqual(names, Counter(PEOPLE))
            self.assertEqual(
                Counter(t for r in blocks for t in TIMES if t in r["text"]),
                Counter(TIMES),
            )
            self.assertEqual(sum(bool(re.search(r"\d", r["text"])) for r in blocks), 4)

    def test_paired_families(self):
        for r, s in zip(self.rows[:256], self.rows[256:], strict=True):
            self.assertNotEqual(r["group"], s["group"])
            for k in ("verb", "item", "count", "negative"):
                self.assertEqual(r["gold"][k], s["gold"][k])
            self.assertEqual(
                re.findall(r"\d+", r["text"]), re.findall(r"\d+", s["text"])
            )
            self.assertEqual(
                r["text"].split(" since ")[1], s["text"].split(" since ")[1]
            )

    def test_single_token_and_role_swaps(self):
        for start in range(0, 512, 16):
            block = self.rows[start : start + 16]
            self.assertEqual(
                [
                    (r["gold"]["negative"], r["role"], r["voice"], r["position"])
                    for r in block
                ],
                list(itertools.product((False, True), (1, -1), (1, -1), (1, -1))),
            )
            for i, r in enumerate(block):
                f = r["gold"]
                a, b = f["actor"], f["recipient"]
                rev = block[i ^ 4]
                self.assertEqual(rev["gold"], dict(f, actor=b, recipient=a))
                swapped = re.sub(
                    r"\w+", lambda m, swap={a: b, b: a}: swap.get(m[0], m[0]), r["text"]
                )
                self.assertEqual(swapped, rev["text"])
                if i < 8:
                    neg = block[i ^ 8]
                    self.assertEqual(neg["gold"], dict(f, negative=True))
                    self.assertNotIn(" not ", r["text"])
                    self.assertEqual(neg["text"].count(" not "), 1)
                    self.assertEqual(neg["text"].replace(" not ", " "), r["text"])

    def test_argument_binding(self):
        # Check the grammatical attachment and negation independently of rendering.
        for i, r in enumerate(self.rows):
            f = r["gold"]
            a, b, v = f["actor"], f["recipient"], PART[f["verb"]]
            neg = " not" if f["negative"] else ""
            obj = rf"(?i:{f['count']}|{SPELL[f['count'] - 2]}) {f['item']}"
            if i < 256:
                forms = {
                    (1, 1): rf"{a} had{neg} {v} {obj} to {b}",
                    (1, -1): rf"To {b}, {a} had{neg} {v} {obj}",
                    (-1, 1): rf"{obj} had{neg} been {v} by {a} to {b}",
                    (-1, -1): rf"{obj} had{neg} been {v} to {b} by {a}",
                }
            else:
                forms = {
                    (1, 1): rf"{a} is the person who has{neg} {v} {obj} to {b}",
                    (1, -1): rf"{b} is the person to whom {a} has{neg} {v} {obj}",
                    (
                        -1,
                        1,
                    ): rf"{a} is the person by whom {obj} have{neg} been {v} to {b}",
                    (
                        -1,
                        -1,
                    ): rf"{b} is the person to whom {obj} have{neg} been {v} by {a}",
                }
            form = forms[r["voice"], r["position"]]
            self.assertRegex(r["text"], rf"^{form} (?:{'|'.join(TIMES)})\.$")

    def test_mutations(self):
        for change in (
            {"voice": -1},
            {"position": -1},
            {"role": -1},
            {"text": self.rows[1]["text"]},
            {"gold": self.rows[8]["gold"]},
        ):
            bad = self.rows.copy()
            bad[0] = {**bad[0], **change}
            with self.assertRaises(ValueError):
                check(bad)
