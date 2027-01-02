"""Checks for the background-only intervention. No query vectors or scores."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from q53_data import load, save, sha
from q55_freeze import digest
from q60_context import compare_choices, inventory, prepare, summary
from q60_panel import ROOT

G = {
    "actor": "Hugo",
    "recipient": "Tess",
    "verb": "mail",
    "count": 4,
    "item": "stamps",
    "negative": False,
}


class TestBackground(unittest.TestCase):
    def test_locks(self):
        for folder, n in ((ROOT, 512), (ROOT / "replica", 256)):
            mapping, keys, lock = inventory(folder)
            self.assertEqual(lock, load(folder / "background-lock.json"))
            self.assertEqual(len(keys), n)
            for text, other in mapping.items():
                self.assertNotEqual(text, other)
                self.assertEqual(
                    text.replace(" not ", " "), other.replace(" not ", " ")
                )
                self.assertEqual(abs(text.count(" not ") - other.count(" not ")), 1)

    def test_batches(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            rows = load(ROOT / "panel.json")[:2]

            def write(rows):
                save(d / "panel.json", rows)
                save(d / "audit.json", {"sha256": sha(d / "panel.json")})

            write(rows)
            lock = prepare(d)
            texts = load(d / "background0.json")
            self.assertEqual(sorted(texts, key=digest), texts)
            self.assertEqual(digest("\n".join(texts)), lock["keys"])
            self.assertEqual(
                {r["text"].replace("was open", "was not open") for r in rows},
                set(texts),
            )
            save(d / "panel.json", [])
            with self.assertRaisesRegex(ValueError, "drift"):
                inventory(d)
            write([*rows, *rows])
            with self.assertRaisesRegex(ValueError, "duplicate"):
                inventory(d)
            write([{"text": "bad source"}])
            with self.assertRaisesRegex(ValueError, "unsupported"):
                inventory(d)

    def test_change_orientation(self):
        g = {"route": "event"}
        frames = [
            G,
            dict(G, negative=True),
            dict(G, actor="Tess", recipient="Hugo", verb="sell"),
        ]
        pairs = [
            compare_choices(g, False, frames, [0, 1], G),
            compare_choices(g, True, frames, [0, 2], G),
        ]
        metrics = summary(pairs)
        self.assertEqual(metrics["available"], 2)
        self.assertEqual(
            metrics["fact"],
            {
                "clear": 1,
                "denied": 1,
                "original": 2,
                "edited": 0,
                "gained": 1,
                "lost": 1,
                "both": 0,
                "changed": 2,
            },
        )
        self.assertEqual(metrics["polarity"]["lost"], 1)
        self.assertEqual(metrics["polarity"]["gained"], 0)
        self.assertEqual(metrics["verb"]["gained"], 1)
        self.assertEqual(metrics["verb"]["lost"], 0)
        self.assertEqual(metrics["direction"]["gained"], 1)

    def test_non_event_stays_in_denominator(self):
        x = compare_choices({"route": "prose"}, True, [None, None], [1, 0], G)
        out = summary([x])
        self.assertEqual(out["rows"], 1)
        self.assertEqual(out["non_event"], 1)
        self.assertEqual(out["available"], 0)
        self.assertEqual(out["caption_changes"], 1)
        self.assertFalse(any(out["polarity"].values()))
        with self.assertRaisesRegex(ValueError, "no comparisons"):
            summary([])
        self.assertEqual(out, json.loads(json.dumps(out)))
