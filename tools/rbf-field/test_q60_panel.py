"""Q60 frozen challenge checks. Each polarity pair differs by its local negation."""

import hashlib
import json
import unittest
from collections import Counter

from q55_frames import PEOPLE
from q60_panel import ROOT, check, generate, signature


class MatchedTransfers(unittest.TestCase):
    def test_frozen(self):
        data = (ROOT / "panel.json").read_bytes()
        audit = json.loads((ROOT / "audit.json").read_text())
        self.assertEqual(hashlib.sha256(data).hexdigest(), audit["sha256"])
        self.assertEqual(audit["previous_panel_pair_overlap"], 0)
        self.assertFalse(any(audit["overlap"].values()))
        rows = json.loads(data)
        check(rows)
        previous = set()
        for p in (ROOT.parent / "q59/panel.json", ROOT.parent / "q59/full/panel.json"):
            previous.update(r["group"] for r in json.loads(p.read_text()))
        self.assertFalse(previous.intersection(r["group"] for r in rows))
        for field in ("verb", "item", "count"):
            m = Counter(str(r["gold"][field]) for r in rows[::16])
            self.assertEqual(m, audit["marginal_blocks"][field])
            self.assertLessEqual(max(m.values()) - min(m.values()), 1)

    def test_balanced_and_matched(self):
        rows = json.loads((ROOT / "panel.json").read_text())
        for i, r in enumerate(rows):
            s = r["text"]
            sg = s.split(". ")
            p = 0 if s.endswith("open.") else 1
            self.assertEqual(" not " in sg[p], r["gold"]["negative"])
            self.assertEqual(" not " in sg[1 - p], bool(i // 128 % 2))
            self.assertEqual(
                rows[i ^ 8]["gold"], dict(r["gold"], negative=not r["gold"]["negative"])
            )
            for j, k in ((1, "position"), (2, "voice"), (4, "role")):
                self.assertEqual(rows[i ^ j][k], -r[k])
                self.assertEqual(signature(r["gold"]), signature(rows[i ^ j]["gold"]))
            if r["gold"]["negative"]:
                sg[p] = sg[p].replace(" not ", " ")
                self.assertEqual(". ".join(sg), rows[i ^ 8]["text"])
        self.assertEqual(len({signature(r["gold"])[2:] for r in rows}), 32)
        for i in range(4):
            names = [
                t
                for r in rows[128 * i : 128 * i + 128 : 16]
                for t in r["group"].split("/")
            ]
            self.assertCountEqual(names, PEOPLE)

    def test_omit(self):
        old = {signature(r["gold"]) for r in generate(set())}
        new = generate(old)
        self.assertFalse(old.intersection(signature(r["gold"]) for r in new))
        self.assertEqual(new, generate(old))

    def test_reject_modified_background_or_target(self):
        rows = json.loads((ROOT / "panel.json").read_text())
        for i in (8, 136, 264, 392):
            with self.subTest(i=i):
                mutated = rows.copy()
                mutated[i] = dict(
                    rows[i], text=rows[i]["text"].replace(" not ", " ", 1)
                )
                with self.assertRaises(ValueError):
                    check(mutated)
