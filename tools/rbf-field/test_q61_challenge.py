"""Independent checks on the source-only challenge and its span accounting."""

import unittest
from collections import Counter

from q61_challenge import PANEL_SHA256, _counts, digest, panel, report


class Challenge(unittest.TestCase):
    def test_frozen_panel(self):
        rows = panel()
        self.assertEqual(digest(rows), PANEL_SHA256)
        self.assertEqual(len(rows), 64)
        for key in ("id", "text"):
            self.assertEqual(len({r[key] for r in rows}), 64)
        self.assertEqual(Counter(len(r["spans"]) for r in rows), {0: 32, 1: 24, 2: 8})
        for r in rows:
            previous = 0
            for start, end in r["spans"]:
                self.assertTrue(previous <= start < end <= len(r["text"]))
                previous = end

    def test_negation_cannot_be_cropped(self):
        row = next(r for r in panel() if r["id"] == "active-02")
        a, b = row["spans"][0]
        self.assertEqual(row["text"][a:b], "Hugo did not sell 2 maps to Kai")
        cropped = _counts(row, [[row["text"].index("sell"), b]])
        self.assertEqual(
            (
                cropped["hits"],
                cropped["denied_hits"],
                cropped["missed"],
                cropped["extra"],
            ),
            (0, 0, 1, 1),
        )

    def test_exact_position_recount(self):
        audit = report()
        rows = panel()
        self.assertEqual(audit["reference_text_overlap"], 0)
        self.assertEqual(set(audit["predictions"]), {r["id"] for r in rows})
        gold = {(r["id"], a, b) for r in rows for a, b in r["spans"]}
        chosen = {
            (key, a, b) for key, spans in audit["predictions"].items() for a, b in spans
        }
        result = audit["all"]
        self.assertEqual(result["hits"], len(gold & chosen))
        self.assertEqual(result["extra"], len(chosen - gold))
        self.assertEqual(result["missed"], len(gold - chosen))
        self.assertEqual(
            result["exact"],
            sum(r["spans"] == audit["predictions"][r["id"]] for r in rows),
        )
        for key, n in result.items():
            self.assertEqual(n, sum(f[key] for f in audit["families"].values()))
