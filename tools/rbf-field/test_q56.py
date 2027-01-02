"""Independent unit checks for fixed-list selection, direction and provenance."""

import copy
import tempfile
import unittest
from pathlib import Path

import numpy as np
from q55_frames import PEOPLE
from q55_freeze import digest
from q55b_generate import phrase
from q56_lock import snapshot
from q56_reference import references
from q56_select import Selector


class DirectionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        axes = np.zeros((2, 1024, 16))
        axes[0, 0, 0] = -1.0
        axes[0, 0, 1] = 1.0
        axes[1, 0, :] = -3 * axes[0, 0, :]
        self.root = Path(folder.name)
        np.savez(
            self.root / "direction.npz",
            people=PEOPLE,
            mean=np.zeros(1024),
            voice=np.zeros(1024),
            offset=0.0,
            axes=axes,
        )
        self.model = Selector(self.root)
        self.x = np.eye(1, 1024)[0]
        self.y = np.zeros((2, 1024))
        self.y[:, 0] = [0.85, 0.83]
        self.y[:, 1] = np.sqrt(1 - self.y[:, 0] ** 2)
        first = {
            "actor": PEOPLE[0],
            "recipient": PEOPLE[1],
            "verb": "give",
            "count": 5,
            "item": "photos",
            "negative": True,
        }
        other = {**first, "actor": first["recipient"], "recipient": first["actor"]}
        self.q = {
            "route": "event",
            "options": [{"text": phrase(f), "frame": f} for f in (first, other)],
        }

    def test_signed_choice_and_cosine(self):
        before = copy.deepcopy(self.q)
        chosen = self.model.select(self.x, self.q, self.y)
        self.assertEqual((chosen["cosine_index"], chosen["index"]), (0, 1))
        self.assertAlmostEqual(chosen["cosine"], 0.83)
        self.assertGreater(chosen["ranking_score"], 0.85)
        self.assertFalse(chosen["verified"])
        self.assertEqual(self.q, before)
        for mode in ("unsigned", "inverted"):
            self.assertEqual(
                self.model.select(self.x, self.q, self.y, mode=mode)["index"], 0
            )
        self.model.offset = np.array(0.5)
        self.assertEqual(self.model.select(self.x, self.q, self.y)["index"], 0)
        self.assertEqual(
            self.model.select(self.x, self.q, self.y, mode="no_voice")["index"], 1
        )

    def test_matching_reordering_and_scaling(self):
        result = self.model.select(self.x, self.q, self.y)
        self.q["options"].reverse()
        other = self.model.select(3 * self.x, self.q, 4 * self.y[::-1])
        self.assertEqual(other["index"], 0)
        self.assertEqual(other["frame"], result["frame"])
        self.assertAlmostEqual(other["role_margin"], result["role_margin"])
        self.assertAlmostEqual(other["cosine"], result["cosine"])

    def test_guard_and_non_event(self):
        self.y[0] = self.x
        self.y[1] = 0.999 * self.x
        choice = self.model.select(self.x, self.q, self.y)
        self.assertEqual(choice["reason"], "near-match")
        self.assertEqual(choice["index"], 0)
        self.assertEqual(
            self.model.select(self.x, self.q, self.y, mode="unprotected")["index"], 1
        )
        for route in ("prose", "caption"):
            q = {
                "route": route,
                "options": [{"frame": None, "text": s} for s in ("abc", "xyz")],
            }
            self.assertEqual(
                self.model.select(self.x, q, self.y)["reason"], "non-event"
            )

    def test_integrity(self):
        key = digest("input")
        cache = {o["text"]: v for o, v in zip(self.q["options"], self.y, strict=True)}

        def lock():
            return snapshot({"input": self.x}, cache, {key: self.q})

        baseline = lock()
        self.y[0, 0] += 0.01
        self.assertNotEqual(baseline["with_vectors"], lock()["with_vectors"])
        self.q["options"].reverse()
        self.assertNotEqual(baseline["ordered_lists"], lock()["ordered_lists"])
        self.q["options"][0]["frame"]["negative"] = False
        with self.assertRaises(ValueError):
            self.model.select(self.x, self.q, self.y)

    def test_invalid_observations(self):
        for x in (np.zeros_like(self.x), self.y, np.full_like(self.x, np.nan)):
            with self.assertRaises(ValueError):
                self.model.select(x, self.q, self.y)
        with self.assertRaises(ValueError):
            self.model.select(self.x, self.q, self.y[:1])

    def test_swap_pairs(self):
        items = list(references().items())
        self.assertEqual(len(items), 3584)
        for (s, left), (t, right) in zip(items[::2], items[1::2], strict=True):
            a, b = left["actor"], left["recipient"]
            self.assertEqual(
                left,
                {**right, "actor": right["recipient"], "recipient": right["actor"]},
            )
            self.assertEqual(s.replace(a, "@").replace(b, a).replace("@", b), t)
            self.assertEqual(a in PEOPLE[:8], b in PEOPLE[:8])
            self.assertEqual(left["voice"] == "passive", (" by " + a) in s)


if __name__ == "__main__":
    unittest.main()
