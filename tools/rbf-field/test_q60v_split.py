"""Split controls use synthetic choices on the public validation inputs."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from q53_data import load, save
from q55_freeze import digest
from q55b_generate import phrase
from q60v_audit import ARMS
from q60v_panel import ROOT
from q60v_split import pairs, polarity_pairs, report, summary


class Split(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load(ROOT / "panel.json")

    def test_order_is_not_an_extra_pair(self):
        rows = self.rows[:6]
        self.assertEqual(pairs(rows[::-1]), [(rows[0]["text"], rows[1]["text"])])
        with self.assertRaisesRegex(ValueError, "order control"):
            pairs(rows[:-1])
        with self.assertRaisesRegex(ValueError, "order control"):
            pairs(rows + rows[-1:])
        with self.assertRaisesRegex(ValueError, "standalone"):
            pairs(rows[1:])

    def test_clock_or_sign_corruption(self):
        rows = self.rows[:6]
        with self.assertRaisesRegex(ValueError, "assertion"):
            pairs([*rows[:-1], dict(rows[-1], evening=rows[-1]["morning"])])
        with self.assertRaisesRegex(ValueError, "clock order"):
            pairs([*rows[:-1], dict(rows[-1], kind="morning_first")])
        g = (rows[0]["morning"], rows[1]["evening"])
        texts = (rows[0]["text"], rows[1]["text"])
        with self.assertRaisesRegex(ValueError, "sign controls"):
            polarity_pairs([texts, texts], [g, g])

    def test_swap_and_matched_polarities(self):
        g = [(r["morning"], r["evening"]) for r in self.rows[4:16:6]]
        result = summary(g, [g[0][::-1], (g[1][0], None)], [[0, 1]])
        self.assertEqual(result["swapped"], 1)
        self.assertEqual(result["neither"], 1)
        self.assertEqual(result["one"], 1)
        self.assertEqual(result["both"], 0)
        complete = summary(g, g, [[0, 1]])
        self.assertEqual(complete["both_polarities"], {"morning": 1, "evening": 1})
        self.assertEqual(complete["all_four"], 1)

    def test_only_standalone_choices_can_score(self):
        # Every dual key is a miss. Only the first two unique paired reads
        # have menus. Give one reader an extra sign error on the first key.
        menus = {digest(r["text"]): [] for r in self.rows}
        picks = {k: dict.fromkeys(ARMS) for k in menus}
        for i in (0, 1, 6, 7):
            r = self.rows[i]
            k = digest(r["text"])
            f = r["morning"] or r["evening"]
            other = dict(f, negative=not f["negative"])
            menus[k] = (
                [phrase(f), phrase(other)]
                + [phrase(dict(f, count=j)) for j in range(2, 12) if j != f["count"]]
                + [phrase(f, "passive"), phrase(other, "passive")]
            )
            picks[k] = dict.fromkeys(ARMS, 0)
            if i == 0:
                picks[k]["q56_13"] = 1
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            save(folder / "panel.json", self.rows)
            save(folder / "menu.json", menus)
            save(folder / "selected.json", picks)
            out = report(folder)
            self.assertEqual(out["distinct_pairs"], 384)
            self.assertEqual(out["distinct_standalone_reads"], 768)
            self.assertEqual(out["non_event_reads"], 764)
            self.assertEqual(out["sign_pairs"], 192)
            self.assertEqual(out["both_offered"], {"9": 2, "13": 2})
            self.assertEqual(out["arms"]["mix_13"]["all_four"], 1)
            self.assertEqual(out["arms"]["q56_13"]["both"], 1)
            self.assertEqual(out["paired"]["mix_13__q56_13"]["repairs"], 1)
            picks[k]["mix_9"] = 10
            save(folder / "selected.json", picks)
            with self.assertRaisesRegex(ValueError, "index outside"):
                report(folder)
