"""Q57 selector invariants on tiny pools without labels or archived scores."""

import itertools
import math
import unittest
from unittest.mock import patch

import numpy as np
import q57_gain as gain
from q55_freeze import digest
from q56_select import ANCHOR
from q57_decide import options, purchase, vectors


def event(x, margin, cosine=0.7):
    plus = {
        "actor": "Aria",
        "recipient": "June",
        "count": 5,
        "verb": "give",
        "negative": False,
        "item": "maps",
    }
    minus = {**plus, "actor": "June", "recipient": "Aria"}
    group = {"options": [{"frame": plus}, {"frame": minus}]}
    choice = {
        "q56": int(margin < 0),
        "gap": abs(margin),
        "cos": [cosine, 0.4],
        "score": [margin, 0.0],
    }
    return gain.profile(np.array(x), group, choice)


def model():
    # A synthetic head: no incremental evidence without two purchased windows.
    return {
        "id": [-3.0] + [0] * 7,
        "time": [3.0] + [0] * 8,
        "comparable": [5.0] + [0] * 7,
        "base": [0.0] * 5,
        "vector": [0.0] * 11,
        "context": [-4.0] + [0] * 13,
        "direction": [0.0, 1.0],
        "cue": [0.0, 1.0, 1.0],
    }


class GainChecks(unittest.TestCase):
    def setUp(self):
        self.pool = [event([1, 0], 0.1), event([1, 1], 2.0)]
        self.notes = [(np.array([1.0, 0]), s) for s in (-1.0, 1.0)]
        self.model = model()

    def test_message_equals_binary_marginal(self):
        for k, odds in itertools.product(
            (-0.95, -0.3, 0, 0.5, 0.95), (-8, -1, 0, 2, 8)
        ):
            one = (1 + k) * math.exp(odds) + 1 - k
            other = (1 - k) * math.exp(odds) + 1 + k
            actual = gain.message(k, odds)
            self.assertAlmostEqual(actual, math.log(one / other))
            self.assertLessEqual(
                abs(actual), min(abs(odds), 2 * math.atanh(abs(k))) + 1e-12
            )
        with self.assertRaises(ValueError):
            gain.message(1.001, 3.0)

    def test_window_mask(self):
        # Rebuild edges on the permitted inputs for each acquisition.
        for left, right in itertools.product((False, True), repeat=2):
            notes = [
                v if paid else None
                for v, paid in zip(self.notes, (left, right), strict=True)
            ]
            edges = gain.edge_scores(self.pool, notes, self.model)
            edge = edges[0, 1]
            self.assertEqual(edge["window"], left and right)
            self.assertEqual(edge["k"] < 0, left and right)
            self.assertEqual(edge["link"] > 0.5, left and right)
            local = gain.infer(self.pool, notes, self.model, edges, mode="local")[0]
            soft = gain.infer(self.pool, notes, self.model, edges)[0]
            self.assertEqual(local, [int(left), 0])
            self.assertEqual(soft, [int(left and right), 0])

    def test_no_duplicate_edge_corroboration(self):
        repeated = [*self.pool, event([1, 0], 0.1), event([0, 1], 0.25)]
        # Even when a duplicate receives a different copy cue, neither
        # occurrence may support a third report. Unique endpoints still work.
        notes = self.notes + self.notes[::-1]
        for order in itertools.permutations(range(4)):
            pool = [repeated[i] for i in order]
            observations = [notes[i] for i in order]
            edges = gain.edge_scores(pool, observations, self.model)
            self.assertEqual(len(edges), 6)
            for (i, j), edge in edges.items():
                self.assertEqual(edge["k"] != 0, {order[i], order[j]} == {1, 3})
            trace = gain.infer(pool, observations, self.model, edges)[3]
            self.assertEqual(len(trace), 1)
            self.assertEqual({order[i] for i in trace[0][:2]}, {1, 3})

    def test_dispute_supervises_parity_only(self):
        rows = [
            {
                "gold": p["f"],
                "event": 42,
                "scenario": 5,
                "family": "dispute",
                "unknown": False,
            }
            for p in self.pool
        ]
        with patch.object(gain, "logistic", side_effect=lambda data: data):
            tasks = gain.fit([self.pool], [self.notes], [rows])
        self.assertEqual(tasks["id"], [])
        self.assertEqual(tasks["time"], [])
        self.assertEqual(len(tasks["base"]), 1)
        self.assertEqual(len(tasks["context"]), 1)

    def test_protection_and_nulls(self):
        for locked in [event([1, 0], 0.1, ANCHOR), event([1, 0], 0.0)]:
            pool = [locked, self.pool[1]]
            self.assertTrue(locked["locked"])
            edges = gain.edge_scores(pool, self.notes, self.model)
            for mode in ("local", "hard", "soft"):
                self.assertEqual(
                    gain.infer(pool, self.notes, self.model, edges, mode)[0], [0, 0]
                )
        edges = gain.edge_scores(self.pool, self.notes, self.model)
        self.assertEqual(
            gain.infer(self.pool, self.notes, self.model, edges, "reuse")[0], [0, 0]
        )
        self.assertEqual(
            gain.infer(self.pool, self.notes, self.model, edges, shrink=0)[0], [0, 0]
        )
        edges[0, 1]["link"] = 0.01
        self.assertEqual(
            gain.infer(self.pool, self.notes, self.model, edges, "identity")[0], [0, 0]
        )

    def test_acquire_and_swap(self):
        for pool, notes, weak in [
            (self.pool, self.notes, 0),
            (self.pool[::-1], self.notes[::-1], 1),
        ]:
            candidates = gain.shortlist(pool)
            self.assertEqual(gain.acquire(pool, candidates, 0), [])
            self.assertEqual(gain.acquire(pool, candidates, 1), [weak])
            self.assertEqual(gain.acquire(pool, candidates, 2), [0, 1])
            edges = gain.edge_scores(pool, notes, self.model)
            choices = gain.infer(pool, notes, self.model, edges)[0]
            self.assertEqual(choices[weak], 1)
            self.assertEqual(choices[1 - weak], 0)

    def test_cue_symmetry_and_absent_observation(self):
        eye = np.eye(4)
        words = [
            gain.note(a, k) for a in ("Aria", "June") for k in ("outgoing", "incoming")
        ]
        anchors = dict(zip(words, eye, strict=True))
        r = self.pool[0]
        values = [gain.observation(r, eye[0], v, anchors)[1] for v in eye]
        self.assertEqual(values, [1.0, -1.0, -1.0, 1.0])
        self.assertIsNone(gain.observation(r, None, eye[0], {}))
        self.assertIsNone(gain.observation(r, eye[0], None, {}))

    def test_window_acquisition_is_blind(self):
        class Restricted:
            def __getitem__(self, index):
                if index != 0:
                    raise AssertionError("borrowed evidence outside purchase")
                return None, None

        self.assertEqual(purchase(self.pool, Restricted(), {}, [0]), [None, None])
        for rate, n in ((0, 0), (10, 2), (25, 5), (100, 20)):
            paid = [
                options(self.pool, [(None, None)] * 2, {}, index, rate)[0]
                for index in range(10)
            ]
            self.assertEqual(sum(map(len, paid)), n)
            self.assertTrue(all(len(set(indices)) == len(indices) for indices in paid))

    def test_label_swap_cannot_change_inputs(self):
        class RestrictedRow(dict):
            def __getitem__(self, name):
                if name not in {"text", "time", "cue"}:
                    raise AssertionError("forbidden evaluation field")
                return super().__getitem__(name)

        k = digest("a")
        r = RestrictedRow(text="a", time="", cue="", event=29, family="chain")
        pool, context = vectors(
            [r],
            {"a": np.array([1.0, 0])},
            {},
            {k: {"options": [{"frame": None}]}},
            {k: {"q56": 0, "cos": [0.5], "gap": None}},
        )
        self.assertTrue(pool[0]["locked"])
        self.assertEqual(context, [(None, None)])

    def test_calibration(self):
        w = gain.logistic([([-1], 0), ([1], 1), ([0.5], 1), ([-0.5], 0)])
        self.assertAlmostEqual(w[0], 0.0)
        self.assertGreater(gain.predict(w, [2.0]), 0)
        with self.assertRaises(ValueError):
            gain.logistic([([1], 1), ([2], 1)])


if __name__ == "__main__":
    unittest.main()
