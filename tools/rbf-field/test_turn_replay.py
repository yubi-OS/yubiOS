"""Public checks independent of the private cache and Cloudflare."""

import unittest

import numpy as np
from nexus_field import load
from turn_followup import evaluate
from turn_read import ROOT, parts
from turn_results import compare, diagnose, draws
from turn_workflow import replay


class Study(unittest.TestCase):
    def test_three_readers(self):
        self.assertEqual(replay(ROOT), load(ROOT / "workflow.json")["conditional"])

    def test_followup(self):
        d = ROOT / "relative"
        self.assertEqual(evaluate(d), load(d / "results.json"))

    def test_bias_and_separation(self):
        x = np.tile([1.0, -1.0], (64, 4, 1)).transpose(0, 2, 1).reshape(512)
        self.assertEqual(diagnose(x)["both"], 256)
        self.assertEqual(diagnose(x + 2)["positive_overwhelmed"], 256)
        self.assertEqual(diagnose(-x)["nonpositive"], 256)

    def test_partition_sampling(self):
        p = np.arange(512) < 256
        result = compare(p, ~p, draws())
        self.assertEqual(result["interval"], [0.0, 0.0])
        self.assertEqual(result["partition_delta"], [1.0, -1.0])

    def test_projection_in_inner_products(self):
        rng = np.random.default_rng(741)
        raw = rng.normal(size=(12, 16, 32))
        x = raw / np.linalg.norm(raw, axis=-1, keepdims=True)
        g = x @ x.transpose(0, 2, 1)
        axis = rng.normal(size=(32, 2))
        ids = [1, 5, 6, 9, 10, 14]
        center = x[:, ids].mean(1)
        inner = (x[:, 0] * center).sum(1) / (center**2).sum(1)
        direct = (x[:, 0] - inner[:, None] * center) @ axis
        projected, _, _ = parts(g, x @ axis, ids)
        np.testing.assert_allclose(projected, direct, atol=1e-12)
        reverse, _, _ = parts(g, x @ axis, list(reversed(ids)))
        np.testing.assert_allclose(reverse, direct, atol=1e-12)
