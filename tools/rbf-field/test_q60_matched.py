"""Verify equal supervision, weighted pair loss and public index replay."""

import unittest
from types import SimpleNamespace

import numpy as np
from q53_data import load
from q55_frames import PEOPLE
from q60_ablate import refits
from q60_adapt import splits
from q60_matched import ARMS, balanced, score
from q60_panel import ROOT
from q60_score import read


class Matched(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(606123)
        self.base = SimpleNamespace(
            mean=rng.normal(size=4), axes=rng.normal(size=(2, 4, len(PEOPLE)))
        )
        self.rows = load(ROOT / "panel.json")[:32]
        self.x = rng.normal(size=(32, 4))
        self.alt = rng.normal(size=(16, 4))
        self.reference = self.rows[:16], self.x[:16]

    def test_unchanged_background_reproduces_prior_fit(self):
        control = refits(self.rows, self.x, self.base)["adapted"]
        result = balanced(
            self.reference, self.base, self.rows[16:], self.x[16:], self.x[16:]
        )
        np.testing.assert_allclose(result.axes, control.axes, atol=1e-12)

    def test_direct_augmented_system(self):
        prior = self.base.axes.copy()
        result = balanced(
            self.reference, self.base, self.rows[16:], self.x[16:], self.alt
        )
        np.testing.assert_array_equal(self.base.axes, prior)
        lhs, rhs = [], []
        for block, vectors, weight in (
            (self.rows[:16], self.x[:16], 1.0),
            (self.rows[16:], self.x[16:], 0.5),
            (self.rows[16:], self.alt, 0.5),
        ):
            design, target = [], []
            for row, v in zip(block, vectors, strict=True):
                z = v - self.base.mean
                design.append(np.r_[z, -0.5 * row["voice"] * z])
                y = np.zeros(len(PEOPLE))
                y[PEOPLE.index(row["gold"]["actor"])] = 1
                y[PEOPLE.index(row["gold"]["recipient"])] = -1
                target.append(y)
            for i in range(16):
                lhs.append(np.sqrt(weight) * design[i])
                rhs.append(np.sqrt(weight) * target[i])
                if not i & 4:
                    scale = np.sqrt(2 * weight) / 2
                    lhs.append(scale * (design[i] - design[i + 4]))
                    rhs.append(scale * (target[i] - target[i + 4]))
        lhs.extend(np.sqrt(0.05) * np.eye(8))
        rhs.extend(np.sqrt(0.05) * prior.reshape(8, -1))
        direct = np.linalg.lstsq(lhs, rhs, rcond=None)[0]
        np.testing.assert_allclose(result.axes.reshape(8, -1), direct, atol=1e-12)

    def test_reject_unmatched_pairs_and_views(self):
        args = (self.reference, self.base, self.rows[16:], self.x[16:])
        with self.assertRaisesRegex(ValueError, "training views"):
            balanced(*args, self.alt[:-1])
        self.rows[16]["voice"] *= -1
        with self.assertRaisesRegex(ValueError, "role pair"):
            balanced(*args, self.alt)

    def test_fold_coverage_and_replay(self):
        for root in (ROOT, ROOT / "replica"):
            rows, menus, choices, _ = read(root)
            coverage = np.zeros(len(rows), dtype=int)
            for fold, (train, test) in enumerate(splits(rows)):
                coverage[test] += 1
                self.assertTrue((test // 16 % 8 == fold).all())
                self.assertTrue((train // 16 % 8 != fold).all())
            np.testing.assert_equal(coverage, 1)
            baseline = [m.index(c["q56"]) for m, c in zip(menus, choices, strict=True)]
            table = {arm: baseline[:] for arm in ARMS}
            replay = score(root, table)
            expected = load(root / "results.json")["arms"]["q56"]
            for arm in ARMS:
                for field, counts in replay["arms"][arm].items():
                    self.assertEqual(counts, expected[field])
            for pair in replay["paired"].values():
                self.assertEqual(pair["fact"]["interval_pp"], [0.0, 0.0])
            table["added"][0] = 9
            with self.assertRaisesRegex(ValueError, "menu index"):
                score(root, table)
