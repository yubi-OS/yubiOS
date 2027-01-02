"""Synthetic tests for the paired numerical recomputation."""

import unittest
from types import SimpleNamespace

import numpy as np
from q55_frames import PEOPLE, VALUES
from q55b_generate import alternatives
from q56_select import Selector
from q60_acquire import expand
from q60_dual import dual, indices, normalize
from q60_head import _fit, predict


class Recompute(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(66002)
        self.frozen = {
            "mean": np.zeros(1024),
            "voice": self.rng.normal(size=1024),
            "offset": np.array(0.25),
            "axes": self.rng.normal(size=(2, 1024, len(PEOPLE))),
        }
        roles = {
            "centers": np.zeros((16, 1024)),
            "axes": np.zeros((16, 1024)),
            "bias": np.arange(16),
        }
        options = alternatives(
            self.rng.normal(size=sum(map(len, VALUES))), np.ones(1024), roles
        )
        self.menu = {"route": "event", "options": options}
        self.frames = [o["frame"] for o in expand(self.menu)["options"]]

    def test_reordered_dual(self):
        z = normalize(self.rng.normal(size=(13, 1024)))
        t = normalize(self.rng.normal(size=(7, 1024)))
        model = _fit(
            [{"gold": f} for f in self.frames], z, SimpleNamespace(**self.frozen)
        )
        u, b, p = dual(z[::-1], self.frames[::-1], t)
        np.testing.assert_allclose(u, model["center"], rtol=0, atol=1e-12)
        np.testing.assert_allclose(b, model["coef"], rtol=0, atol=1e-11)
        np.testing.assert_allclose(p, (t - u) @ model["coef"], rtol=0, atol=1e-11)
        with self.assertRaises(ValueError):
            dual(z, self.frames[1:], t)

    def test_distances_on_both_menus(self):
        baseline = Selector.__new__(Selector)
        vars(baseline).update(self.frozen)
        state = {
            **self.frozen,
            "center": np.zeros(1024),
            "coef": self.rng.normal(size=(1024, 23)),
        }
        for group in (self.menu, expand(self.menu)):
            for _ in range(8):
                x = normalize(self.rng.normal(size=1024))
                v = self.rng.normal(size=(len(group["options"]), 1024))
                expected = predict(state, x, group, v, expanded=group is not self.menu)
                ref = baseline.select(x, group, v)["index"]
                self.assertEqual(
                    indices(x, v, group, self.frozen, x @ state["coef"]),
                    (ref, expected),
                )
                v[3] = x
                self.assertEqual(
                    indices(x, v, group, self.frozen, x @ state["coef"]), (3, 3)
                )
                with self.assertRaises(ValueError):
                    indices(x, v[:-1], group, self.frozen, x @ state["coef"])

    def test_bad_vector(self):
        with self.assertRaises(ValueError):
            normalize(np.zeros(1024))
        with self.assertRaises(ValueError):
            normalize(np.ones(512))
