"""Synthetic, offline checks for the opt-in projected reader."""

import unittest
from copy import deepcopy
from unittest.mock import Mock, patch

import numpy as np
import ssm
import test_ssm
from q55_frames import PEOPLE
from q55b_generate import parse
from q56_select import WEIGHT
from turn_select import SURFACES, Projected, coordinates, mirrors, tangent


class ProjectedSelection(unittest.TestCase):
    # Reuse the tiny event generator, without importing or inheriting its tests.
    command = test_ssm.TestRuntime.command
    write_cache = test_ssm.TestRuntime.write_cache

    def setUp(self):
        test_ssm.TestRuntime.setUp(self)
        network = patch("ssm_text.cloudflare", side_effect=AssertionError("network"))
        self.live = network.start()
        self.addCleanup(network.stop)
        self.addCleanup(self.live.assert_not_called)
        axes = np.zeros((2, 1024, len(PEOPLE)))
        axes[0, :, 0] = self.a + 2 * self.b
        axes[1, :, 0] = -self.b
        self.path = self.root / "direction.npz"
        np.savez(
            self.path,
            people=PEOPLE,
            mean=0.5 * self.c,
            voice=self.a + self.c,
            offset=0.0,
            axes=axes,
        )
        self.reader = Projected(self.root)
        self.proposal = self.model.propose(self.a)
        self.options = self.proposal["options"]
        self.extra = mirrors(self.proposal)[1:]
        self.bank = {}
        for row in (self.a, self.b):
            group = self.model.propose(row)
            self.bank.update(
                {o["text"]: self.a + self.b + self.c for o in group["options"]}
            )
            self.bank.update({s: self.a + self.b - self.c for s in mirrors(group)})
        self.decode = ("decode", self.root / "a.f32", "--weights", self.root)
        self.feedback = ("--cache", self.cache, "--selector", "projected")

    def test_decode_opt_in_and_mirror_budget(self):
        self.write_cache(dict(reversed(list(self.bank.items()))))
        expected = self.command(
            *self.decode, "--cache", self.cache, "--selector", "q56"
        )
        self.assertEqual(expected, self.command(*self.decode, "--cache", self.cache))
        self.assertEqual(expected["selected"]["index"], 0)
        result = self.command(*self.decode, *self.feedback)
        selected = result["selected"]
        self.assertFalse(result["verified"] or selected["verified"])
        self.assertEqual(selected["selector"], "projected")
        self.assertEqual(result["options"], self.options)
        self.assertEqual((selected["index"], selected["candidates"]), (5, 9))
        self.assertEqual(selected["caption"], self.options[5]["text"])
        self.assertNotIn(selected["caption"], self.extra)
        self.assertAlmostEqual(selected["direction_gap"], -WEIGHT / 4)
        self.assertAlmostEqual(selected["cosine"], 1 / np.sqrt(3))
        cache = ssm.Embeddings(self.cache, False)
        with patch.object(cache, "get", wraps=cache.get) as lookup:
            ssm.decode(self.a, self.model, cache, selector=self.reader)
        self.assertEqual(
            [call.args[0] for call in lookup.call_args_list],
            [[o["text"] for o in self.options], self.extra],
        )

    def test_judge_endpoints_and_conservative_gate(self):
        self.write_cache(self.bank)
        args = (
            "judge",
            self.root / "a.f32",
            self.root / "b.f32",
            "--weights",
            self.root,
            *self.feedback,
        )
        out = self.command(*args)
        self.assertEqual(out["reader"], "event")
        self.assertFalse(out["verified"])
        for key, index in [("premise", 5), ("claim", 0)]:
            selected = out[key]["selected"]
            self.assertEqual(
                (selected["selector"], selected["index"]), ("projected", index)
            )
            self.assertFalse(selected["verified"])
        self.assertEqual(self.command(*args, "--conservative")["decision"], "abstain")

    def test_missing_mirror_weights_or_feedback_fail_closed(self):
        del self.bank[self.extra[-1]]
        self.write_cache(self.bank)
        self.command(*self.decode, *self.feedback, expected=2)
        self.command(*self.decode, "--selector", "projected", expected=2)
        self.assertEqual(
            self.command(*self.decode, "--cache", self.cache)["selected"]["selector"],
            "q56",
        )
        self.path.unlink()
        self.command(*self.decode, *self.feedback, expected=2)
        self.assertEqual(
            self.command(*self.decode, "--cache", self.cache)["selected"]["selector"],
            "cosine",
        )

    def test_anchor_and_non_event_use_no_swaps(self):
        self.write_cache(
            {
                o["text"]: self.a if i == 3 else self.c
                for i, o in enumerate(self.options)
            }
        )
        item = self.command(*self.decode, *self.feedback)["selected"]
        self.assertEqual(
            (item["index"], item["reason"], item["fallback"]), (3, "near-match", "q56")
        )
        other = {"route": "prose", "options": [{"text": "A sentence.", "frame": None}]}
        embeddings = Mock()
        item = self.reader.select(
            self.a, other, np.stack([self.b]), embeddings=embeddings
        )
        self.assertEqual((item["reason"], item["fallback"]), ("non-event", "q56"))
        embeddings.get.assert_not_called()

    def test_exact_swap_and_invalid_inventory(self):
        self.assertEqual(
            mirrors(self.proposal),
            [
                "Hugo sent 2 maps to Aria.",
                "2 maps were sent to Aria by Hugo.",
                "Hugo sent Aria 2 maps.",
                "Aria was sent 2 maps by Hugo.",
                "Hugo sent two maps to Aria.",
                "Hugo sent Aria two maps.",
            ],
        )
        for dst, src in [(1, 0), (2, 7), (5, 0), (6, 5)]:
            bad = deepcopy(self.proposal)
            bad["options"][dst] = bad["options"][src]
            with self.assertRaises(ValueError):
                mirrors(bad)
        bad = deepcopy(self.proposal)
        bad["options"][0]["frame"]["actor"] = "Hugo"
        with self.assertRaises(ValueError):
            mirrors(bad)
        with self.assertRaises(ValueError):
            mirrors({"options": self.options[:-1]})

    def test_projector_and_swap_odd_terms(self):
        keys = np.stack([self.bank[o["text"]] for o in self.options])
        reverse = np.stack([self.bank[s] for s in mirrors(self.proposal)])
        center, r, terms, h = coordinates(
            self.reader, self.a, self.proposal, keys, reverse
        )
        self.assertAlmostEqual(h, 0.5)
        np.testing.assert_allclose(center, (self.a + self.b) / np.sqrt(3), atol=1e-12)
        np.testing.assert_allclose(r, (self.a - self.b) / 2, atol=1e-12)
        np.testing.assert_allclose(terms, np.array([-0.5, 0.25]) * WEIGHT)
        self.assertAlmostEqual(float(r @ center), 0.0)
        np.testing.assert_allclose(tangent(r, -3 * center), r, atol=1e-12)
        swapped = deepcopy(self.proposal)
        for i, option in enumerate(self.options):
            text = (
                option["text"]
                .replace("Aria", "@")
                .replace("Hugo", "Aria")
                .replace("@", "Hugo")
            )
            swapped["options"][i] = {"text": text, "frame": parse(text)}
        self.assertEqual(mirrors(swapped), [self.options[j]["text"] for j in SURFACES])
        other = keys.copy()
        other[list(SURFACES)] = reverse
        other[5] = keys[0]
        m, v, parts, voice = coordinates(
            self.reader, self.a, swapped, other, keys[list(SURFACES)]
        )
        np.testing.assert_allclose(m, center, atol=1e-12)
        np.testing.assert_allclose(v, r, atol=1e-12)
        np.testing.assert_allclose(parts, -terms)
        self.assertEqual(voice, h)
        reverse[0] = self.c
        with self.assertRaises(ValueError):
            coordinates(self.reader, self.a, self.proposal, keys, reverse)

    def test_zero_center_and_identical_key_tie(self):
        self.assertIsNone(tangent(self.a, 0 * self.a))
        for reverse, reason in [
            (-self.c, "degenerate center"),
            (self.c, "direction tie"),
        ]:
            self.reader.axes.fill(0)
            vectors = np.stack([self.c] * 9)
            vectors[5] = reverse
            bank = Mock()
            bank.get.return_value = dict.fromkeys(self.extra, reverse)
            selected = self.reader.select(
                self.a, self.proposal, vectors, embeddings=bank
            )
            self.assertEqual(
                (selected["reason"], selected["fallback"], selected["index"]),
                (reason, "q56", 0),
            )
            self.assertFalse(selected["verified"])
