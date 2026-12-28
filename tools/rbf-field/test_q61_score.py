"""Scorer controls with no encoder and no experiment output."""

import json
import unittest

from q55b_generate import parse, phrase
from q61_score import score

A = parse("Aria gave 3 maps to Hugo.")
B = parse("Hugo did not sell 5 coins to Aria.")
TEXT = phrase(A) + " " + phrase(B)
LEFT = [0, len(phrase(A)) - 1]
RIGHT = [len(phrase(A)) + 1, len(TEXT) - 1]


def slot(f, span=None):
    return {"menu": [phrase(f)], "index": 0, "span": span}


def fixture():
    rows = [
        {
            "id": str(b),
            "block": b,
            "family": "dualA",
            "text": TEXT,
            "spans": [LEFT, RIGHT],
            "gold": [A, B],
        }
        for b in range(16)
    ]
    picks = {
        r["id"]: {"learned": [slot(A, LEFT), slot(B, RIGHT)], "naive": [slot(A)]}
        for r in rows
    }
    return rows, picks


class Score(unittest.TestCase):
    def test_primary_and_partial(self):
        result = score(*fixture())
        json.dumps(result, allow_nan=False)
        p = result["primary"]
        self.assertEqual(p["sign_flip_two_sided"], 2 / 65536)
        self.assertEqual(p["interval_pp"], [100.0, 100.0])
        self.assertTrue(p["passes"])
        self.assertEqual((p["repairs"], p["harms"]), (16, 0))
        naive = result["arms"]["naive"]["dual"]
        self.assertEqual(
            (naive["missed"], naive["exact_slots"], naive["exact"]), (16, 16, 0)
        )
        self.assertEqual((naive["report_reads"], naive["source_reads"]), (16, 0))
        ok = result["arms"]["learned"]["dual"]
        self.assertEqual((ok["boundary_precision"], ok["boundary_recall"]), (1, 1))

    def test_multiset_and_ties(self):
        rows, picks = fixture()
        for methods in picks.values():
            methods["learned"] = [slot(B), slot(A)]
            methods["naive"] = [slot(A), slot(A)]
        result = score(rows, picks)
        self.assertEqual(result["primary"]["sign_flip_two_sided"], 1)
        self.assertFalse(result["primary"]["passes"])
        self.assertEqual(result["arms"]["learned"]["dual"]["unordered"], 16)
        self.assertEqual(result["arms"]["naive"]["dual"]["unordered"], 0)
        self.assertEqual(result["arms"]["learned"]["dual"]["offered"], 0)

    def test_defer_is_a_slot(self):
        rows, picks = fixture()
        rows.append(
            {
                "id": "none",
                "block": 0,
                "family": "control",
                "text": "No entries.",
                "gold": [],
                "spans": [],
            }
        )
        picks["none"] = {
            "learned": [],
            "naive": [{"menu": [], "index": None, "span": [0, 10]}],
        }
        arms = score(rows, picks)["arms"]
        ok, err = [arms[k]["families"]["control"] for k in ("learned", "naive")]
        self.assertEqual((ok["exact"], ok["boundary_exact"]), (1, 1))
        self.assertEqual(
            (err["exact"], err["unordered"], err["extra"], err["deferred"]),
            (0, 0, 1, 1),
        )

    def test_crossed_and_novel(self):
        rows, picks = fixture()
        picks["0"]["naive"] = [
            slot(dict(A, item=B["item"])),
            slot(dict(B, verb="show")),
        ]
        counts = score(rows, picks)["arms"]["naive"]["dual"]
        self.assertEqual(
            (counts["recombined"], counts["new_fields"], counts["crossed_payload"]),
            (1, 1, 1),
        )
        self.assertEqual((counts["either"], counts["report_reads"]), (15, 16))

    def test_invalid_inputs(self):
        rows, picks = fixture()
        with self.assertRaises(ValueError):
            score(rows[:-1], picks)
        with self.assertRaises(ValueError):
            score(rows[:-1], {r["id"]: picks[r["id"]] for r in rows[:-1]})
        for change in (
            {"span": RIGHT},
            {"menu": ["invalid"]},
            {"index": True},
            {"index": -1},
        ):
            picks["0"]["learned"][0] = slot(A, LEFT) | change
            with self.assertRaises(ValueError):
                score(rows, picks)
