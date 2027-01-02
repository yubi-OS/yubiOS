"""Q55 anti-leakage, scoring and abstention checks. No live calls."""

import unittest
from unittest.mock import patch

import numpy as np
from q55_audit import parse
from q55_data import panels
from q55_fit import ridge
from q55_frames import VALUES, challenge, fact, reference, render
from q55_generate import make_frames, select
from q55_variants import examples
from ssm import eligible, judge


class Q55(unittest.TestCase):
    def test_group_split(self):
        a, b, c = panels()
        old = {
            frozenset((t["actor"], t["recipient"]))
            for t in reference() + list(examples().values())
        }
        new = {frozenset((t["actor"], t["recipient"])) for t in a + b}
        self.assertFalse(old & new)
        self.assertEqual(len(c), 32)
        self.assertEqual(len(a), 256)

    def test_roundtrip(self):
        for r in challenge() + reference():
            self.assertEqual(parse(render(r)), fact(r))
        for t in (
            "I sent 7 maps to Ben.",
            "It happened.",
            "Aria sent 4 maps to Aria.",
            "Aria was given a map.",
        ):
            self.assertIsNone(parse(t))

    def test_symmetric_identity_and_signed_order(self):
        scores = np.concatenate([np.arange(len(b), dtype=float) for b in VALUES])
        options = make_frames(scores)
        self.assertEqual(len({o["text"] for o in options}), 9)
        for i in range(0, 8, 2):
            x, y = [r["frame"] for r in options[i : i + 2]]
            self.assertEqual({**x, "actor": x["recipient"], "recipient": x["actor"]}, y)
        # Selection only sees the fixed candidates and their generated embeddings.
        a, b = np.eye(2, 1024)
        p = {"route": "event", "options": options[:2]}
        self.assertEqual(select(a, p, [b, a])["index"], 1)
        self.assertEqual(select(a, p, [a, a])["index"], 0)

    def test_centering(self):
        x = np.eye(3, 1024)
        y = np.eye(3)
        fit = ridge(x, y, 0.5)
        self.assertTrue(np.allclose(fit["offset"], y.mean(0)))
        with self.assertRaises(ValueError):
            ridge(x, y, 0)
        with self.assertRaises(ValueError):
            ridge(x, y[:2], 1)

    def test_deferred_is_not_unknown(self):
        high = {"frame": fact(challenge()[0]), "cosine": 0.9995}
        low = {**high, "cosine": 0.99949}
        self.assertTrue(eligible(high))
        self.assertFalse(eligible(low))
        self.assertFalse(eligible({"frame": None, "cosine": 1.0}))
        with patch("ssm.decode", side_effect=[{"selected": a} for a in (high, low)]):
            result = judge(None, None, None, object(), None, True)
        self.assertEqual(result["decision"], "abstain")
        self.assertFalse(result["verified"])
