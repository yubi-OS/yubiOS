"""No network, private embeddings or evaluation rows needed."""

import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
from q54_decoder import unit
from q55_frames import PEOPLE
from q55b_generate import phrase
from q56_select import Selector
from q60_head import VERBS, _fit, _training, margins, predict, validate


def event(expanded=False):
    f = {
        "actor": "Aria",
        "recipient": "Tess",
        "item": "tickets",
        "count": 3,
        "verb": "lend",
        "negative": False,
    }
    other = dict(f, actor="Tess", recipient="Aria")
    frames = [f] * 5 + [other, dict(f, verb="give"), dict(f, negative=True), f]
    if expanded:
        frames.extend(
            [
                dict(other, verb="give"),
                dict(other, negative=True),
                dict(f, verb="give", negative=True),
                dict(other, verb="give", negative=True),
            ]
        )
    styles = {1: "passive", 2: "dative", 3: "recipient", 8: "dative"}
    return {
        "route": "event",
        "options": [
            {"frame": a, "text": phrase(a, styles.get(i, "active"), i in (4, 8))}
            for i, a in enumerate(frames)
        ],
    }


class Joint(unittest.TestCase):
    def setUp(self):
        # Orthogonal source and candidate keys eliminate all literal preferences.
        eye = np.eye(14, 1024)
        self.x = eye[0]
        self.v = eye[1:]
        self.state = {
            "center": np.zeros(1024),
            "coef": np.zeros((1024, len(PEOPLE) + len(VERBS) + 1)),
            "mean": np.zeros(1024),
            "voice": np.zeros(1024),
            "offset": np.array(0.0),
            "axes": np.zeros((2, 1024, len(PEOPLE))),
        }
        validate(self.state)

    def test_frozen_candidate_support(self):
        panel = event(True)
        before = deepcopy(panel)
        u = self.state["coef"][0]
        u[PEOPLE.index("Tess")] = 3
        u[len(PEOPLE) + VERBS.index("give")] = 2
        u[-1] = 1
        # In the original bank a reversed report cannot also switch verb or sign.
        self.assertEqual(predict(self.state, self.x, event(), self.v[:9]), 5)
        self.assertEqual(predict(self.state, self.x, panel, self.v, expanded=True), 12)
        self.assertEqual(
            predict(self.state, self.x, panel, self.v, expanded=True, mode="role"), 5
        )
        self.assertEqual(
            predict(self.state, self.x, panel, self.v, expanded=True, mode="fields"), 11
        )
        self.assertEqual(panel, before)
        bad = deepcopy(panel)
        bad["options"][12] = bad["options"][11]
        with self.assertRaises(ValueError):
            predict(self.state, self.x, bad, self.v, expanded=True)

    def test_q56_rank_and_singleton_guard(self):
        q = Selector.__new__(Selector)
        rng = np.random.default_rng(6007)
        for k in ("axes", "voice"):
            self.state[k] = rng.normal(size=self.state[k].shape)
        for k in ("mean", "axes", "voice", "offset"):
            setattr(q, k, self.state[k])
        for expanded in (False, True):
            panel = event(expanded)
            vectors = rng.normal(size=(len(panel["options"]), 1024))
            rank = margins(self.state, self.x, panel, vectors)[-1]
            baseline = q.select(self.x, panel, vectors)
            self.assertEqual(int(rank.argmax()), baseline["index"])
            self.assertAlmostEqual(rank.max(), baseline["ranking_score"], places=12)
            vectors[4] = self.x
            self.assertEqual(
                predict(self.state, self.x, panel, vectors, expanded=expanded), 4
            )
            vectors[0] = np.nan
            with self.assertRaises(ValueError):
                predict(self.state, self.x, panel, vectors, expanded=expanded)
        with self.assertRaises(ValueError):
            predict(self.state, self.v[:2], event(), self.v[:9])
        self.assertEqual(
            predict(
                self.state,
                self.x,
                {"route": "prose", "options": [{}, {}]},
                np.stack((self.v[0], self.x)),
            ),
            1,
        )

    def test_primal_dual_agreement(self):
        rows = [{"gold": o["frame"]} for o in event(True)["options"]]
        z = unit(np.random.default_rng(1201).normal(size=(len(rows), 1024)))
        model = _fit(rows, z, SimpleNamespace(**self.state))
        t = np.array(
            [
                [int(f["actor"] == a) - int(f["recipient"] == a) for a in PEOPLE]
                + [int(f["verb"] == v) for v in VERBS]
                + [2 * int(f["negative"]) - 1]
                for f in (r["gold"] for r in rows)
            ]
        )
        u = z - z.mean(0)
        dual = u.T @ np.linalg.solve(u @ u.T + 0.01 * np.eye(len(u)), t)
        np.testing.assert_allclose(dual, model["coef"], rtol=0, atol=1e-11)
        model["axes"][0, 1, 2] = np.nan
        with self.assertRaises(ValueError):
            validate(model)

    def test_tampered_training_panel(self):
        with TemporaryDirectory() as temp:
            (Path(temp) / "panel.json").write_text("[]")
            with self.assertRaisesRegex(ValueError, "training receipt"):
                _training([temp])
