"""Offline relative-clause probes must never enlarge the output list."""

import unittest
from unittest.mock import patch

import ssm
import test_turn_select
from turn_relative import Relative, keys


class RelativeSelection(unittest.TestCase):
    command = test_turn_select.ProjectedSelection.command
    write_cache = test_turn_select.ProjectedSelection.write_cache

    def setUp(self):
        test_turn_select.ProjectedSelection.setUp(self)
        self.relative = ("--cache", self.cache, "--selector", "relative")
        self.probes = keys(self.options[0]["frame"])
        self.bank.update(zip(self.probes, (self.a, self.b), strict=True))

    def test_roles_change_both_ways_without_emitting_probes(self):
        neg = self.model.propose(self.b)["options"]
        probes = keys(neg[0]["frame"])
        self.assertEqual(
            self.probes,
            [
                "Hugo was the one to whom Aria sent 2 maps.",
                "Aria was the one to whom Hugo sent 2 maps.",
            ],
        )
        self.assertEqual(
            probes[1], "Aria was the one to whom Hugo did not send 2 maps."
        )
        self.bank.update(zip(probes, (self.a, self.b), strict=True))
        self.write_cache(self.bank)
        args = (
            "judge",
            self.root / "a.f32",
            self.root / "b.f32",
            "--weights",
            self.root,
        )
        base = self.command(*args, *self.feedback)
        out = self.command(*args, *self.relative)
        for key, opts, i in [("premise", self.options, 0), ("claim", neg, 5)]:
            selected = out[key]["selected"]
            self.assertEqual(base[key]["selected"]["index"], 5 - i)
            self.assertEqual(out[key]["options"], opts)
            self.assertEqual(
                (selected["selector"], selected["relative_used"]), ("relative", True)
            )
            self.assertEqual((selected["index"], selected["candidates"]), (i, 9))
            self.assertEqual(selected["caption"], opts[i]["text"])
            self.assertEqual(selected["frame"], opts[i]["frame"])
            self.assertFalse(
                selected["verified"] or out[key]["verified"] or out["verified"]
            )
            self.assertAlmostEqual(selected["cosine"], 1 / (3**0.5))
        # The probe has cosine 1, but the emitted caption does not.
        self.assertEqual(
            self.command(*args, *self.relative, "--conservative")["decision"], "abstain"
        )

    def test_competing_maximum_or_tie_keeps_projection(self):
        for name, change in [
            (
                "stronger original",
                {
                    self.options[3]["text"]: 2 * self.a + self.b,
                    self.probes[0]: self.a + self.b,
                },
            ),
            (
                "stronger mirror",
                {self.extra[1]: self.a, self.probes[0]: self.a + self.b},
            ),
            ("equal mirror", {self.extra[1]: self.a}),
            ("equal probes", {self.probes[1]: self.a}),
        ]:
            with self.subTest(name=name):
                self.write_cache(self.bank | change)
                base = self.command(*self.decode, *self.feedback)["selected"]
                self.assertEqual(base["reason"], "direction")
                out = self.command(*self.decode, *self.relative)["selected"]
                self.assertEqual(
                    out, {**base, "selector": "relative", "relative_used": False}
                )

    def test_anchor_bypasses_all_auxiliary_keys(self):
        self.write_cache(
            {
                o["text"]: self.a if i == 4 else self.c
                for i, o in enumerate(self.options)
            }
        )
        selected = self.command(*self.decode, *self.relative)["selected"]
        self.assertEqual(
            (selected["reason"], selected["fallback"], selected["index"]),
            ("near-match", "q56", 4),
        )
        self.assertFalse(selected["relative_used"])

    def test_explicit_selection_requires_probes_feedback_and_weights(self):
        self.assertIsInstance(ssm._selector("relative", self.root), Relative)
        del self.bank[self.probes[1]]
        self.write_cache(self.bank)
        self.command(*self.decode, *self.relative, expected=2)
        self.command(*self.decode, "--selector", "relative", expected=2)
        self.assertEqual(
            self.command(*self.decode, *self.feedback)["selected"]["selector"],
            "projected",
        )
        self.assertEqual(
            self.command(*self.decode, "--cache", self.cache)["selected"]["selector"],
            "q56",
        )
        self.path.unlink()
        self.command(*self.decode, *self.relative, expected=2)

    def test_runtime_still_validates_selected_option(self):
        self.write_cache(self.bank)
        cache = ssm.Embeddings(self.cache, False)
        reader = Relative(self.root)
        choice = ssm.decode(self.a, self.model, cache, selector=reader)["selected"]
        self.assertTrue(choice["relative_used"])
        for edit in [
            {"caption": self.probes[0]},
            {"index": 9},
            {"verified": True},
            {"frame": None},
            {"cosine": 1.0},
        ]:
            with (
                self.subTest(edit=edit),
                patch.object(reader, "select", return_value=choice | edit),
                self.assertRaises(ValueError),
            ):
                ssm.decode(self.a, self.model, cache, selector=reader)
