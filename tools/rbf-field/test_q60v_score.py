"""Validation design and numerical tests independent of observed scores."""

import unittest

import numpy as np
from q55_frames import PEOPLE
from q55b_generate import alternatives
from q56_select import Selector
from q60_acquire import expand
from q60v_changes import tally
from q60v_panel import SEED, generate, texts, unused
from q60v_run import rank
from q60v_runtime import MixedCheck
from q60v_score import binding, by_view, contrast


class Validation(unittest.TestCase):
    def test_binding_is_joint(self):
        row = generate()[4]
        a, b = row["morning"], row["evening"]
        crossed = dict(a, count=b["count"])
        self.assertEqual(binding(a, b, a), "exact")
        self.assertEqual(binding(a, b, b), "exact")
        self.assertEqual(binding(a, b, None), "deferred")
        self.assertEqual(binding(a, b, crossed), "recombined")
        self.assertEqual(binding(a, b, dict(crossed, verb="other")), "new_verb")
        metrics = by_view([row], [crossed], [[crossed]])
        self.assertEqual(metrics["crossed_count_item"], 1)
        self.assertEqual(metrics["neither_offered"], 1)
        self.assertEqual(metrics["either_at_chosen_role"], 0)
        other = dict(a, actor=b["actor"], recipient=b["recipient"])
        menu = [[a, other]]
        self.assertEqual(by_view([row], [other], menu)["offered_at_chosen_role"], 0)
        self.assertEqual(by_view([row], [a], menu)["offered_at_chosen_role"], 1)
        changed = dict(row, evening=dict(b, negative=not a["negative"]))
        self.assertEqual(by_view([changed], [a], menu)["opposite_sign_fact"], 1)
        with self.assertRaises(ValueError):
            by_view([row], [a], [[a, b]])

    def test_pair_population(self):
        self.assertEqual(set(sum(unused(), ())), set(PEOPLE))
        rows = generate()
        self.assertEqual(len(texts(rows)), 2304)
        for i in range(0, len(rows), 6):
            a, b, c, d, e, f = rows[i : i + 6]
            self.assertEqual(
                c["text"], d["text"].replace("proposal not to", "proposal to")
            )
            self.assertEqual(a["morning"], e["morning"])
            self.assertEqual(b["evening"], f["evening"])
            self.assertEqual(a["morning"]["actor"], b["evening"]["recipient"])
            for k in ("verb", "item", "count"):
                self.assertNotEqual(a["morning"][k], b["evening"][k])

    def test_small_cluster_tail(self):
        draws = np.random.default_rng(SEED).integers(8, size=(20000, 8))
        a = np.ones((8, 48), dtype=bool)
        b = np.zeros_like(a)
        self.assertEqual(contrast(a, a, draws)["sign_flip_two_sided"], 1)
        self.assertEqual(contrast(a, b, draws)["sign_flip_two_sided"], 2 / 256)
        a[1:] = False
        self.assertFalse(contrast(a, b, draws)["passes"])
        with self.assertRaises(ValueError):
            contrast(a.T, b.T, draws)

    def test_chord_and_cosine(self):
        rng = np.random.default_rng(8847)
        state = {
            "mean": np.zeros(1024),
            "center": np.zeros(1024),
            "voice": rng.normal(size=1024),
            "offset": np.array(0.0),
            "axes": rng.normal(size=(2, 1024, 16)),
            "coef": rng.normal(size=(1024, 23)),
        }
        role = Selector.__new__(Selector)
        for k in ("mean", "voice", "offset", "axes"):
            setattr(role, k, state[k])
        check = MixedCheck(role, state)
        from q55_frames import VALUES

        router = {
            "centers": np.zeros((16, 1024)),
            "axes": np.zeros((16, 1024)),
            "bias": np.arange(16),
        }
        for _ in range(8):
            x = rng.normal(size=1024)
            logits = rng.normal(size=sum(map(len, VALUES)))
            opts = alternatives(logits, x, router)
            menu = expand({"route": "event", "options": opts})["options"]
            keys = rng.normal(size=(13, 1024))
            strings = [o["text"] for o in menu]
            ids = rank(x, strings, dict(zip(strings, keys)), (role, role, state))
            for n in (9, 13):
                result = check.select(
                    x, {"route": "event", "options": menu[:n]}, keys[:n]
                )
                self.assertFalse(result["verified"])
                self.assertEqual(ids[f"mix_{n}"], result["index"])
                self.assertEqual(
                    result["frame"]["actor"], menu[ids[f"q56_{n}"]]["frame"]["actor"]
                )

    def test_abstention(self):
        self.assertTrue(all(i is None for i in rank(None, [], {}, None).values()))
        self.assertEqual(tally(None, None, {})["repaired"], 0)
        with self.assertRaises(ValueError):
            rank(None, ["x"] * 13, {}, None)
