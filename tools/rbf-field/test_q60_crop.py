"""Test the Q60 source crop and public scoring without private vectors."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from q53_data import load, save
from q55_freeze import digest
from q60_crop import SIZES, _changed, availability, crop, inventory, miss, prepare, score
from q60_panel import ROOT
from q60_score import read


class TestCrop(unittest.TestCase):
    def test_keep_exact_words_in_either_position(self):
        for sentence in (
            "To Tess, Hugo did not give any flowers before noon.",
            "Tess has shown Hugo the letter.",
            "Three cards were given by Tess to Hugo.",
        ):
            self.assertEqual(crop(f"The lock was not open. {sentence}"), sentence)
            self.assertEqual(crop(f"{sentence} The lock was open."), sentence)

    def test_reject_ambiguous_and_unsupported(self):
        for text in (
            "Tess sold Hugo maps. Hugo gave Tess books.",
            "Tess sold maps. Hugo gave books.",
            "Tess lent Tess maps. Hugo gave books.",
            "Tess saw Hugo. Milo mailed stamps.",
            "Tess saw Hugo. Milo mailed stamps to Iris. Hugo gave Iris books.",
            "Tess lent Hugo maps.",
        ):
            with self.assertRaises(ValueError):
                crop(text)

    def test_both_locked_screens_and_batch_order(self):
        for root in (ROOT, ROOT / "replica"):
            mapping, keys, lock = inventory(root)
            self.assertEqual(lock, load(root / "crop-lock.json"))
            self.assertEqual(sorted(mapping.values(), key=digest), keys)
            with TemporaryDirectory() as tmp:
                path = Path(tmp)
                for name in ("audit.json", "panel.json"):
                    (path / name).write_bytes((root / name).read_bytes())
                self.assertEqual(prepare(path), lock)
                self.assertEqual(
                    [
                        t
                        for i in range(0, len(keys), 192)
                        for t in load(path / f"crop{i}.json")
                    ],
                    keys,
                )
                save(path / "panel.json", [])
                with self.assertRaisesRegex(ValueError, "panel drift"):
                    inventory(path)

    def test_reacquisition_preserves_text_and_records_vector_drift(self):
        expected = {"feedback0": ["texts", "array"]}
        different = {"feedback0": ["texts", "other"]}
        with self.assertRaisesRegex(ValueError, "changed input vectors"):
            _changed(expected, different, False)
        self.assertEqual(_changed(expected, different, True), ["feedback0"])
        for invalid in ({}, {"feedback0": ["other", "array"]}):
            with self.assertRaisesRegex(ValueError, "changed batch texts"):
                _changed(expected, invalid, True)

    def test_reach_gaps_distinguish_missing_combinations(self):
        gold = {"verb": "send", "negative": True}
        other = dict(gold, verb="give")
        self.assertIsNone(miss(gold, [gold]))
        self.assertEqual(miss(gold, [None]), "non_event")
        self.assertEqual(miss(gold, [other]), "verb")
        self.assertEqual(miss(gold, [other, dict(gold, negative=False)]), "combination")
        reach = availability(
            [(None, "verb", None), ("verb", None, None)], ["send", "give"]
        )
        self.assertEqual((reach["gained"], reach["lost"]), (1, 0))
        self.assertEqual(reach["misses"]["full"], {"verb": 1})
        self.assertEqual(reach["missing_verbs"]["full"], {"send": 1})
        self.assertEqual(reach["cropped"], 2)

    def test_frozen_indices_reproduce_original_scores(self):
        for root in (ROOT, ROOT / "replica"):
            _, menus, choices, _ = read(root)
            indices = {
                arm: [
                    m.index(c[arm]) for m, c in zip(menus, choices, strict=True)
                ]
                for arm in SIZES
            }
            replay = score(root, indices)
            published = load(root / "results.json")["arms"]
            for arm in SIZES:
                for field, counts in replay["arms"]["crop_" + arm].items():
                    self.assertEqual(counts, published[arm][field])
                contrast = replay["comparisons"][f"crop_{arm}__{arm}"]["fact"]
                self.assertEqual((contrast["repairs"], contrast["harms"]), (0, 0))
            # The two views agree after reacquisition, despite one changed
            # caption relative to the primary experiment.
            indices["q56"][0] = (indices["q56"][0] + 1) % 9
            fresh = score(root, indices, indices)
            self.assertEqual(fresh["baseline_vs_sealed"]["q56"]["caption_changes"], 1)
            self.assertEqual(fresh["arms"]["crop_q56"], fresh["arms"]["q56"])
            for invalid in (-1, 9, True):
                indices["q56"][0] = invalid
                with self.assertRaisesRegex(ValueError, "outside menu"):
                    score(root, indices)
