"""Synthetic public recount with paired losses, ties and missing events."""

import json
import unittest
from hashlib import sha256
from itertools import product

from q55b_generate import phrase
from q62_recount import _predictions, _tail, recount


def _fixture():
    rows, menus, choices = [], {}, {}
    gold = {
        "actor": "Iris",
        "recipient": "Esme",
        "verb": "show",
        "count": 7,
        "item": "keys",
        "negative": False,
    }
    rev = dict(gold, actor="Esme", recipient="Iris")
    menu = [
        phrase(gold),
        phrase(gold, "passive"),
        phrase(gold, "dative"),
        phrase(gold, "recipient"),
        phrase(gold, spell=True),
        phrase(rev),
        phrase(dict(gold, verb="lend")),
        phrase(dict(gold, negative=True)),
        phrase(gold, "dative", spell=True),
        phrase(dict(rev, verb="lend")),
        phrase(dict(rev, negative=True)),
        phrase(dict(gold, verb="lend", negative=True)),
        phrase(dict(rev, verb="lend", negative=True)),
    ]
    for panel, block, view, i in product(
        ("prefix", "suffix"), range(16), ("clean", "yes", "no"), range(32)
    ):
        text = f"{panel} {block} {view} {i}"
        key = sha256(text.encode()).hexdigest()
        rows.append(
            {"text": text, "panel": panel, "block": block, "noise": view, "gold": gold}
        )
        menus[key] = menu
        loss = view == "clean" or (panel == "suffix" and block >= 8)
        choices[key] = {
            "q62_13": 5 if loss else 1,
            "matched_13": 6,
            "q56_13": 1 if loss else 5,
        }
    return rows, menus, choices


class Recount(unittest.TestCase):
    def test_exact_signs(self):
        self.assertEqual(_tail([0] * 16), 1)
        self.assertEqual(_tail([2, 2, 2, 0]), 0.25)
        self.assertEqual(_tail([1, 1, -2, 4]), 0.625)

    def test_complete_and_direction(self):
        rows, menus, choices = _fixture()
        result = recount(rows[::-1], menus, choices)
        self.assertEqual(result, json.loads(json.dumps(result)))
        full = result["prefix"]["q56"]["fact"]
        self.assertEqual(
            full,
            {
                "q62": 1024,
                "baseline": 0,
                "n": 1024,
                "wins": 1024,
                "losses": 0,
                "p": 2 / 65536,
                "delta_pp": 100,
                "ci_pp": [100, 100],
            },
        )
        self.assertEqual(result["prefix"]["matched"]["fact"], full)
        direction = result["prefix"]["matched"]["direction"]
        self.assertEqual(direction["baseline"], 1024)
        self.assertEqual(direction["wins"], 0)
        tied = result["suffix"]["q56"]["fact"]
        self.assertEqual(tied["wins"], 512)
        self.assertEqual(tied["losses"], 512)
        self.assertEqual(tied["p"], 1)
        self.assertEqual(tied["ci_pp"], [-50, 50])

    def test_deferrals_and_drift(self):
        rows, menus, choices = _fixture()
        key = sha256(rows[32]["text"].encode()).hexdigest()
        menus[key] = []
        choices[key] = dict.fromkeys(choices[key])
        got = recount(rows, menus, choices)["prefix"]["q56"]["fact"]
        self.assertEqual((got["q62"], got["n"]), (1023, 1024))
        with self.assertRaisesRegex(ValueError, "coverage"):
            recount([*rows, rows[0]], menus, choices)
        with self.assertRaisesRegex(ValueError, "views"):
            recount(rows[1:], menus, choices)
        rows[0]["gold"] = dict(rows[0]["gold"], item="maps")
        with self.assertRaisesRegex(ValueError, "views"):
            recount(rows, menus, choices)

    def test_malformed(self):
        _, menus, choices = _fixture()
        menu, picks = next(iter(menus.values())), next(iter(choices.values()))
        for bad in (-1, 13, True, 2.5, None):
            with self.assertRaisesRegex(ValueError, "index"):
                _predictions(menu, dict(picks, q62_13=bad))
        with self.assertRaisesRegex(ValueError, "empty"):
            _predictions([], picks)
        with self.assertRaisesRegex(ValueError, "menu"):
            _predictions(menu[:-1], picks)
        with self.assertRaisesRegex(ValueError, "combinations"):
            _predictions([*menu[:-1], "Iris lent 8 books to Esme."], picks)
