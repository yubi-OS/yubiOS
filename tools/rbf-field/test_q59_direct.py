"""Full-coordinate lens, fusion and lock checks with no corpus or network."""

import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from nexus_blind import mirror
from q55_frames import PEOPLE
from q55_freeze import digest
from q55b_generate import parse
from q56_select import Selector
from q59_direct import median, normalize, read, transform, verify


class Lens(unittest.TestCase):
    def test_two_charts_and_both_poles(self):
        rng = np.random.default_rng(59)
        p = normalize(rng.normal(size=1024))
        x = normalize(rng.normal(size=(20, 1024)))
        h = (x @ p)[:, None]
        for power in (0.5, 1, 2, 4):
            y = transform(x, p, power)
            height = (y @ p)[:, None]
            np.testing.assert_allclose(np.linalg.norm(y, axis=1), 1, atol=1e-13)
            np.testing.assert_allclose(
                (y - height * p) / (1 + height),
                power * (x - h * p) / (1 + h),
                atol=1e-13,
            )
            np.testing.assert_allclose(transform(y, p, 1 / power), x, atol=1e-13)
            poles = np.stack((p, -p))
            np.testing.assert_allclose(transform(poles, p, power), poles, atol=1e-13)

    def test_reject_degeneracy(self):
        for bad in (np.zeros(1024), np.ones(1023), np.full(1024, np.nan)):
            with self.assertRaises(ValueError):
                normalize(bad)
        with self.assertRaises(ValueError):
            median(np.ones((9, 1024)))
        with self.assertRaises(ValueError):
            transform(np.eye(1, 1024), np.ones(1024), 0)


class Fusion(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.weights = temp.name
        self.x = np.eye(1, 1024)[0]
        self.p = self.x[::-1].copy()
        np.savez(
            self.weights + "/direction.npz",
            people=PEOPLE,
            mean=0.4 * self.p,
            axes=np.zeros((2, 1024, len(PEOPLE))),
            voice=self.p,
            offset=0.0,
        )
        self.head = Selector(self.weights)
        self.names = [
            "Aria sent 2 maps to Hugo.",
            "2 maps were sent to Hugo by Aria.",
            "Aria sent Hugo 2 maps.",
            "Hugo was sent 2 maps by Aria.",
            "Aria sent two maps to Hugo.",
            "Hugo sent 2 maps to Aria.",
            "Aria gave 2 maps to Hugo.",
            "Aria did not send 2 maps to Hugo.",
            "Aria sent Hugo two maps.",
        ]
        self.group = {
            "route": "event",
            "options": [{"text": s, "frame": parse(s)} for s in self.names],
        }
        self.bank = dict.fromkeys(mirror(self.group), -self.x)
        # All original keys lie on the equator. The scale correction must
        # cancel the common chord contraction, including for the literal swap.
        for i, c in enumerate((0.2, 0.1, 0, 0.5, -0.2, 0.45, 0.1, 0, 0.3)):
            v = self.x * c
            v[i + 1] = np.sqrt(1 - c * c)
            self.bank[self.names[i]] = v

    def test_distinct_literal_and_best(self):
        base, fused, best, _ = read(self.x, self.group, self.bank, self.head, self.p)
        self.assertEqual(best, 3)
        self.assertAlmostEqual(base, 0.05)
        self.assertAlmostEqual(fused, 0.05 + 0.5 * (0.2 - 0.45))

    def test_choices_require_correct_sign_and_caption(self):
        key = digest("observation")
        inputs = {"observation": self.x}, {key: self.group}, self.bank, {}
        with (
            patch("q59_direct.prep", return_value=inputs),
            patch("q59_direct.checkpoint", return_value=self.head),
        ):
            choices = {key: {"fusion": self.names[5]}}
            report = verify(".", self.weights, choices)
            self.assertEqual(report["changes_from_projected"], 1)
            self.assertEqual(report["fusion_checked"], 1)
            with self.assertRaisesRegex(ValueError, "incomplete"):
                verify(".", self.weights, {})
            choices[key]["fusion"] = self.names[3]
            with self.assertRaisesRegex(ValueError, "caption mismatch"):
                verify(".", self.weights, choices)
            self.bank[self.names[5]] = -self.x
            self.assertEqual(verify(".", self.weights, choices)["reverse"], 0)
            choices[key]["fusion"] = self.names[0]
            with self.assertRaisesRegex(ValueError, "caption mismatch"):
                verify(".", self.weights, choices)


if __name__ == "__main__":
    unittest.main()
