"""Public receipt tests and synthetic reader reload, without training arrays."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import q60v_fit as fit
from q53_data import load, save
from q55_frames import PAST, PEOPLE


class FullFit(unittest.TestCase):
    def test_training_receipts(self):
        changed = []
        self.assertEqual([name for name, _, _ in fit.ADDED], ["primary", "replica"])
        for tag, root, n in fit.ADDED:
            source = load(root / "lists.json")["source"]
            background = load(root / "context.json")["batches"]
            expected = fit._expected(root)
            self.assertEqual(
                expected,
                load(root / "adapt.json")["background_batches"]
                | {k: expected[k] for k in source},
            )
            self.assertTrue(all(expected[k] == v for k, v in background.items()))
            changed.extend((tag, k) for k in source if source[k] != expected[k])
            mapping, _, lock = fit.inventory(root)
            self.assertEqual(len(mapping), n)
            self.assertEqual(lock, load(root / "background-lock.json"))
        self.assertEqual(changed, [("primary", "source192")])

    def test_reject_changed_background_or_source_order(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            save(d / "lists.json", {"source": {"source0": ["a", "v"]}})
            save(d / "context.json", {"batches": {"background0": ["b", "w"]}})
            for text, vector in (("wrong", "w"), ("a", "wrong")):
                data = {"source0": [text, "new"], "background0": ["b", vector]}
                save(d / "recollection.json", {"batches": data})
                with self.assertRaisesRegex(ValueError, "receipt drift"):
                    fit._expected(d)

    def test_load_checks_models_and_prior(self):
        state = {
            "mean": np.zeros(1024),
            "voice": np.zeros(1024),
            "offset": np.array(0.0),
            "axes": np.zeros((2, 1024, len(PEOPLE))),
        }
        joint = {
            **state,
            "center": np.zeros(1024),
            "coef": np.zeros((1024, len(PEOPLE) + len(PAST) + 1)),
        }
        with (
            TemporaryDirectory() as tmp,
            patch.object(fit, "verify", return_value=SimpleNamespace(**state)),
            patch.object(fit, "_manifest", return_value={"history": 1536}),
        ):
            d = Path(tmp)
            np.savez_compressed(d / "role.npz", axes=state["axes"] + 1)
            np.savez_compressed(d / "joint.npz", **joint)
            save(d / "fit.json", {"history": 1536, "models": fit._models(d)})
            base, role, loaded = fit.readers(d, d)
            np.testing.assert_array_equal(base.axes, loaded["axes"])
            np.testing.assert_array_equal(role.axes, base.axes + 1)
            np.savez_compressed(d / "joint.npz", **dict(joint, axes=role.axes))
            with self.assertRaisesRegex(ValueError, "changed fit"):
                fit.readers(d, d)
            save(d / "fit.json", {"history": 1536, "models": fit._models(d)})
            with self.assertRaisesRegex(ValueError, "prior drift"):
                fit.readers(d, d)
