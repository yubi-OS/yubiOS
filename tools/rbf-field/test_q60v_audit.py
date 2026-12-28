"""Independent validation replay with synthetic choices and deliberate drift."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from q55_frames import PEOPLE
from q55b_generate import phrase
from q60v_audit import ARMS, KINDS, _choices, _contrast, report


def _fixture():
    rows, menus, selected = [], {}, {}
    for a, b in zip(PEOPLE[::2], PEOPLE[1::2]):
        group = "/".join(sorted((a, b)))
        am = {
            "actor": a,
            "recipient": b,
            "verb": "lend",
            "count": 2,
            "item": "maps",
            "negative": False,
        }
        pm = dict(am, actor=b, recipient=a, verb="give", count=4, item="cards")
        for kind in KINDS:
            f = pm if kind == "evening" else am
            rev = dict(f, actor=f["recipient"], recipient=f["actor"])
            menu = [
                phrase(f),
                phrase(f, "passive"),
                phrase(f, "recipient"),
                phrase(f, "dative"),
                phrase(f, spell=True),
                phrase(rev),
                phrase(dict(f, verb="send")),
                phrase(dict(f, negative=True)),
                phrase(f, "dative", True),
                phrase(dict(rev, verb="send")),
                phrase(dict(rev, negative=True)),
                phrase(dict(f, verb="send", negative=True)),
                phrase(dict(rev, verb="send", negative=True)),
            ]
            for i in range(48):
                text = f"{group} {i} {kind}"
                key = hashlib.sha256(text.encode()).hexdigest()
                rows.append(
                    {
                        "id": text,
                        "text": text,
                        "kind": kind,
                        "group": group,
                        "morning": am if kind != "evening" else None,
                        "evening": pm
                        if kind == "evening" or kind.endswith("_first")
                        else None,
                    }
                )
                menus[key] = menu
                selected[key] = dict.fromkeys(ARMS, 6)
                selected[key]["mix_13"] = 1
                selected[key]["base_9"] = 5
    return rows, menus, selected


def _replay(rows, menus, selected):
    with tempfile.TemporaryDirectory() as folder:
        for name, obj in (("panel", rows), ("menu", menus), ("selected", selected)):
            (Path(folder) / (name + ".json")).write_text(
                json.dumps(obj), encoding="utf-8"
            )
        return report(folder)


class PublicAudit(unittest.TestCase):
    def test_unordered_views_and_non_event(self):
        rows, menus, selected = _fixture()
        key = next(iter(menus))
        menus[key] = ["Unknown."]
        selected[key] = dict.fromkeys(ARMS)
        result = _replay(rows[::-1], menus, selected)
        self.assertEqual(result["rows"], 2304)
        self.assertEqual(result["families"]["solo"]["repairs"], 383)
        for family in ("proposal", "dual"):
            paired = result["families"][family]
            self.assertEqual(paired["repairs"], 768)
            self.assertEqual(paired["difference_pp"], 100)
            self.assertEqual(paired["sign_flip_two_sided"], 2 / 256)
        for kind, view in result["kinds"].items():
            n = 383 if kind == "solo" else 384
            self.assertEqual(view["rows"], 384)
            self.assertEqual(view["non_event"], 384 - n)
            self.assertEqual(view["offered"], {"9": n, "13": n})
            self.assertEqual(view["arms"]["base_9"]["direction"], 0)
            self.assertEqual(view["arms"]["q56_13"]["direction"], n)
            self.assertEqual(view["arms"]["q56_13"]["verb"], 0)
            self.assertEqual(view["arms"]["mix_13"]["fact"], n)
            comparison = view["mix_13_vs_q56_13"]
            self.assertEqual(comparison["repairs"], n)
            self.assertEqual(comparison["sign_flip_two_sided"], 2 / 256)
            self.assertEqual(sum(comparison["dyad_deltas"]), n)

    def test_discordant_dyads_and_ties(self):
        mixed = _contrast([2, -1] + [0] * 6, 2, 1)
        self.assertEqual(mixed["sign_flip_two_sided"], 1)
        aligned = _contrast([2, 1] + [0] * 6, 3, 0)
        self.assertEqual(aligned["sign_flip_two_sided"], 0.5)

    def test_invalid_indices_and_direction_drift(self):
        _, menus, selected = _fixture()
        menu, picks = next(iter(menus.values())), next(iter(selected.values()))
        for arm, w in ARMS.items():
            for j in (False, -1, w, None, 0.5):
                with self.assertRaisesRegex(ValueError, "index"):
                    _choices(menu, {**picks, arm: j})
        with self.assertRaisesRegex(ValueError, "roles"):
            _choices(menu, dict(picks, mix_9=5))
        with self.assertRaisesRegex(ValueError, "non-event"):
            _choices(menu[:2], picks)
        with self.assertRaisesRegex(ValueError, "arms"):
            _choices(menu, dict(picks, extra=0))

    def test_wrong_view_and_duplicate_id(self):
        rows, menus, selected = _fixture()
        rows[0]["morning"] = dict(rows[0]["morning"], negative=True)
        with self.assertRaisesRegex(ValueError, "contexts"):
            _replay(rows, menus, selected)
        rows[0]["id"] = rows[1]["id"]
        with self.assertRaisesRegex(ValueError, "identity"):
            _replay(rows, menus, selected)
