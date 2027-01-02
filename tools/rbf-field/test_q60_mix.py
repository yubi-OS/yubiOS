"""Controlled role disagreement, unavailable combinations and public replay."""

import unittest

import numpy as np
from q55_frames import PEOPLE
from q56_select import Selector
from q60_head import VERBS
from q60_mix import ARMS, score, select
from q60_panel import ROOT
from q60_score import read
from test_q60_head import event


class Mixed(unittest.TestCase):
    def setUp(self):
        self.x, *keys = np.eye(14, 1024)
        self.keys = np.array(keys)
        self.role = Selector.__new__(Selector)
        self.role.mean = self.role.voice = np.zeros(1024)
        self.role.offset = np.array(0.0)
        self.role.axes = np.zeros((2, 1024, len(PEOPLE)))
        self.role.axes[0, 0, PEOPLE.index("Tess")] = 5
        self.joint = {
            "center": np.zeros(1024),
            "coef": np.zeros((1024, len(PEOPLE) + len(VERBS) + 1)),
            "mean": self.role.mean,
            "voice": self.role.voice,
            "offset": self.role.offset,
            "axes": np.zeros_like(self.role.axes),
        }
        z = self.joint["coef"][0]
        z[PEOPLE.index("Aria")] = 2
        z[len(PEOPLE) + VERBS.index("give")] = 3
        z[-1] = 1

    def test_full_combination_requires_expansion(self):
        # Q56 favors Tess, Q60 favors Aria and a denied gift. Nine offers
        # only the affirmative loan in Tess's direction.
        small = select(self.x, event(), self.keys[:9], self.role, self.joint)
        large = select(self.x, event(True), self.keys, self.role, self.joint)
        self.assertEqual(small, {"q56_9": 5, "q60_9": 6, "mix_9": 5})
        self.assertEqual(large, {"q56_13": 5, "q60_13": 11, "mix_13": 12})
        self.assertFalse(self.joint["axes"].any())

    def test_near_match_preserved(self):
        self.keys[3] = self.x
        result = select(self.x, event(True), self.keys, self.role, self.joint)
        self.assertEqual(set(result.values()), {3})

    def test_control_and_direction_checks(self):
        rows, menus, choices, _ = read(ROOT)
        baseline = [m.index(c["q56"]) for m, c in zip(menus, choices, strict=True)]
        matched = {
            "q56_balanced_background": baseline,
            "balanced_background": baseline,
        }
        table = {arm: baseline[:] for arm in ARMS}
        result = score(ROOT, table, matched)
        self.assertEqual(result["paired"]["mix_13__q56_13"]["fact"]["repairs"], 0)
        self.assertEqual(len(rows), 512)
        table["mix_9"][0] = 5 if baseline[0] != 5 else 0
        with self.assertRaisesRegex(ValueError, "direction"):
            score(ROOT, table, matched)
        table["q56_9"][0] = table["mix_9"][0]
        with self.assertRaisesRegex(ValueError, "controls"):
            score(ROOT, table, matched)
        table["q56_9"][0] = 9
        with self.assertRaisesRegex(ValueError, "menu index"):
            score(ROOT, table, matched)
