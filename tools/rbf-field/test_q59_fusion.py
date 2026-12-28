"""Regression tests for the signed transfer experiment and public receipts."""

import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
from q53_data import load
from q59_fusion import ROOT, literal, predict
from q59_information import price
from q59_results import bridge, evaluate, recorded


class TransferChecks(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(906)
        self.x = self.rng.normal(size=(44, 10))
        self.z = self.rng.normal(size=(44, 7))
        self.people = np.repeat(["a", "b"], 22)
        self.y = np.sign(self.x[:, 1])

    def test_only_odd_channels_carry_sign(self):
        train = (self.x, self.z, self.people, self.y)
        for use_lens in (False, True):
            for interact in (False, True):
                m = predict(train, (self.x, self.z), interact, use_lens)
                n = predict(train, (-self.x, self.z), interact, use_lens)
                self.assertGreater(np.linalg.norm(m), 0.1)
                np.testing.assert_allclose(m, -n, atol=1e-13)

    def test_omission_and_single_query_invariance(self):
        test = self.x[:1], self.z[:1]
        train = (self.x, self.z, self.people, self.y)
        before = predict(train, test, omit="a")
        self.y[:22] *= -1
        np.testing.assert_allclose(
            before, predict(train, (self.x, self.z), omit="a")[:1], atol=1e-13
        )
        with self.assertRaises(ValueError):
            predict((self.x, self.z, np.repeat("a", 44), self.y), test, omit="a")

    def test_exact_literal_decomposition(self):
        x = self.rng.normal(size=(19, 16, 64))
        x = x / np.linalg.norm(x, axis=-1, keepdims=True)
        g = x @ x.transpose(0, 2, 1)
        native = g[:, 0, 1] - g[:, 0, 6]
        for power in (0.5, 1, 2, 4):
            full, gain, shift = literal(g, power)
            np.testing.assert_allclose(full, gain + shift, atol=2e-14)
            np.testing.assert_array_equal(np.sign(gain), np.sign(native))
            if power == 1:
                np.testing.assert_allclose(full, native, atol=2e-14)
                np.testing.assert_array_equal(shift, 0)
            flip = np.arange(16)
            flip[1], flip[6] = 6, 1
            other = literal(g[:, flip, :][:, :, flip], power)
            np.testing.assert_allclose(full, -other[0], atol=2e-14)

    def test_changed_choice_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for f in ROOT.glob("*.json"):
                shutil.copyfile(f, p / f.name)
            with (p / "selected.json").open("a") as fp:
                fp.write(" ")
            with self.assertRaisesRegex(ValueError, "changed selected"):
                recorded(p)

    def test_public_scoring(self):
        out = evaluate(ROOT)
        self.assertEqual(out, load(ROOT / "results.json"))
        self.assertEqual(out["unique"], out["unique_frame"])
        self.assertEqual(out["arms"]["fusion"], out["arms"]["native_fusion"])
        for s in out["arms"].values():
            self.assertLessEqual(s["fact"]["hits"], s["role"]["hits"])
            self.assertEqual(s["return"]["same_frame"], 256)

    def test_postlock_sensitivity(self):
        out = bridge(ROOT)
        self.assertEqual(out, load(ROOT / "bridge.json"))
        for counts in out.values():
            self.assertEqual(counts["possible"], 9414 * 16 * 4)
            self.assertEqual(counts["cases"], 11664 * 16 * 4)
            self.assertLessEqual(counts["false_exclusion"], counts["verdict"])

    def test_independent_cost_dp(self):
        p = price()
        self.assertEqual(p, load(ROOT / "information.json"))
        joint = load(ROOT / "joint.json")["targets"]["envelope"]
        self.assertAlmostEqual(
            p["none"]["mean"], joint["comparison"]["adaptive"]["mean_reads"], places=6
        )
        for rec in p.values():
            self.assertLessEqual(rec["total"], p["none"]["total"])


if __name__ == "__main__":
    unittest.main()
