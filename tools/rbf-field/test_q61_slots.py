"""Check the two-slot diagnostic without new reports or private weights."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import q61_slots as slots


class TwoSlots(unittest.TestCase):
    def test_history_preserves_clause_order(self):
        batches, triples = slots._history()
        self.assertEqual(sum(len(v[0]) for v in batches.values()), 2304)
        self.assertEqual(len(triples), 768)
        self.assertEqual(len({x for x, _, _ in triples}), 768)
        orders = {(a, b) for _, a, b in triples}
        self.assertEqual(len(orders), 768)
        for source, a, b in triples:
            self.assertEqual(source, a[:-1] + ", while the " + b[4:])
            self.assertIn((b, a), orders)

    def test_reject_corrupt_training_batch(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "validation"
            folder.mkdir()
            (folder / "source0.f32").write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError, "source vector drift"):
                slots.fit(tmp)

    def test_sum_ridge_and_two_normalized_outputs(self):
        # Centered inputs have opposite signs on coordinate zero. The same
        # coordinate predicts the first event's axis and its reverse in slot two.
        basis = np.eye(4, 1024)
        x = np.stack((basis[0], -basis[0]))
        y = basis[1:3]
        model = slots._fit(x * 5, y * 8, y[::-1])
        self.assertEqual(slots.RIDGE, 0.01)
        np.testing.assert_allclose(
            model.coef[0], np.hstack((y[0] - y[1], y[1] - y[0])) / 2.01
        )
        np.testing.assert_array_equal(model.center, np.zeros(1024))
        np.testing.assert_array_equal(model.target, np.tile(y.mean(0), 2))
        out = slots.predict(model, x[0])
        self.assertEqual(out.dtype, np.float32)
        self.assertEqual(out.shape, (2, 1024))
        np.testing.assert_allclose(np.linalg.norm(out, axis=1), 1, atol=1e-7)
        self.assertEqual(out.argmax(1).tolist(), [1, 2])
        np.testing.assert_array_equal(slots.predict(model, 4 * x[1]), out[::-1])
        original = slots.receipt(model)
        self.assertEqual(json.loads(json.dumps(original)), original)
        changed = model._replace(target=model.target + 1)
        self.assertNotEqual(
            slots.receipt(changed)["weights_sha256"], original["weights_sha256"]
        )

    def test_predict_rejects_missing_and_extra_inputs(self):
        with patch.object(slots, "_history", side_effect=AssertionError):
            for bad in (
                np.zeros(1024),
                np.ones(1023),
                np.ones((2, 1024)),
                np.full(1024, np.inf),
                np.full(1024, np.nan),
                np.ones(1024, dtype=complex),
            ):
                with self.assertRaises(ValueError):
                    slots.predict(None, bad)
