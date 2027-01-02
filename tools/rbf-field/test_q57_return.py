"""Independent return checks on small, deterministic two-axis fixtures."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import q57_return as audit
from q53_data import load, save, sha
from q55_frames import PEOPLE
from q55_freeze import digest
from q55b_generate import parse
from q56_select import Selector

ORIGINAL = "Kai sold 3 maps to Nora."
REVERSE = "Nora sold 3 maps to Kai."
PARAPHRASE = "3 maps were sold to Nora by Kai."
NEGATIVE = "Kai did not sell 3 maps to Nora."


def event(*texts):
    return {
        "route": "event",
        "options": [{"text": s, "frame": parse(s)} for s in texts],
    }


class ReturnTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name)
        np.savez(
            root / "direction.npz",
            people=PEOPLE,
            axes=np.zeros((2, 1024, len(PEOPLE))),
            voice=np.zeros(1024),
            mean=np.zeros(1024),
            offset=0.0,
        )
        self.model = Selector(root)
        self.x, self.y = np.eye(2, 1024, dtype="<f4")

    def test_partial_list(self):
        group = event(NEGATIVE, ORIGINAL)
        row = audit._compare(self.model, {ORIGINAL: self.x}, ORIGINAL, group)
        self.assertTrue(row["present"])
        self.assertFalse(row["complete"])
        self.assertFalse(row["bypass"])
        self.assertIsNone(row["after"])
        # An unseen cosine tie can put a different text in first position.
        row = audit._compare(
            self.model, {ORIGINAL: self.x, NEGATIVE: self.x}, ORIGINAL, group
        )
        self.assertTrue(row["bypass"])
        self.assertEqual(row["after"], NEGATIVE)
        self.assertTrue(row["same_roles"])
        self.assertFalse(row["same_fact"])

    def test_semantic_return(self):
        cache = {ORIGINAL: self.x, PARAPHRASE: self.x + 0.2 * self.y, REVERSE: self.y}
        row = audit._compare(self.model, cache, ORIGINAL, event(REVERSE, PARAPHRASE))
        self.assertTrue(row["complete"])
        self.assertTrue(row["same_fact"])
        self.assertFalse(row["same_text"])
        self.assertFalse(row["bypass"])
        self.assertEqual(row["reason"], "direction")

    def test_staged_supplement(self):
        root = self.root
        save(root / "rank.json", {})
        groups = {digest("source"): event(ORIGINAL, REVERSE)}
        choices = [("source", 0), ("source", 0)]
        new = {ORIGINAL: event(NEGATIVE, ORIGINAL)}

        def locked(weights, path):
            return self.model, {ORIGINAL: self.x, REVERSE: self.y}, groups

        with (
            patch.object(audit, "_locked", locked),
            patch.object(audit, "_regenerate", return_value=new),
        ):
            plan = audit.prepare(root, root, choices)
            self.assertEqual(plan["missing"], 1)
            self.assertEqual(load(root / "reread0.json"), [NEGATIVE])
            report = audit.audit(root, root, choices)
            self.assertEqual(report["unresolved"], [0, 1])
            self.assertEqual(report["failures"], [])
            self.y.tofile(root / "reread0.f32")
            report = audit.audit(root, root, choices, rows=True)
            self.assertEqual(report["unique_captions"], 1)
            self.assertEqual(report["same_text"], 2)
            self.assertEqual(report["bypass"], 2)
            self.assertEqual(report["rows"][0]["frame"], parse(ORIGINAL))
            self.assertEqual(report["missing_keys"], 0)
            save(root / "reread0.json", [REVERSE])
            with self.assertRaises(ValueError):
                audit.audit(root, root, choices)

    def test_orientation_union_and_bad_index(self):
        root = self.root
        worlds = {"test": [[{"text": "s"}]], "replica": [[{"text": "s"}]]}
        save(root / "worlds.json", worlds)
        save(root / "design.json", {"worlds": sha(root / "worlds.json")})
        save(root / "picks.json", {digest("s"): {"q56": 1, "score": [0.3, 0.5, 0.4]}})
        groups = {digest("s"): event(ORIGINAL, REVERSE, PARAPHRASE)}
        self.assertEqual(
            audit._captions(groups, audit._possible(root, groups)),
            [REVERSE, PARAPHRASE],
        )
        with self.assertRaises(ValueError):
            audit._captions(groups, [("s", -1)])


if __name__ == "__main__":
    unittest.main()
