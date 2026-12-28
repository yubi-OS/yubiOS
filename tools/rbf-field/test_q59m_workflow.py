"""Offline integration tests. No private embeddings needed."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import ssm
from q53_data import load
from q55_freeze import digest
from q56_select import Selector
from q59d_bridge import probes
from q59m_focus import Focus, gate, interpolate, ridge
from q59m_results import FULL, evaluate
from q59m_verify import replay


class Workflow(unittest.TestCase):
    def invoke(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(ssm.main(list(args)), 0)
        return json.loads(out.getvalue())

    def test_discover(self):
        example = FULL / "discovery/example.json"
        self.assertEqual(
            self.invoke("discover", str(example)),
            load(FULL / "discovery/example-receipt.json"),
        )
        short = self.invoke("discover", str(example), "--budget", "59")
        self.assertIsNone(short["joint"])
        self.assertEqual(short["prediction"], "defer")
        self.assertLessEqual(short["cost"], 59)

    def test_query_only(self):
        q = load(FULL / "discovery/example.json")["query"]
        self.assertEqual(
            probes(q),
            [
                "Gemma showed exactly 3 badges to Uma.",
                "Exactly 3 badges were shown to Uma by Gemma.",
                "Uma showed exactly 3 badges to Gemma.",
                "Exactly 3 badges were shown to Gemma by Uma.",
            ],
        )

    def test_source_and_caption_check(self):
        panel = load(FULL / "panel.json")
        a, b = panel[0]["text"], panel[8]["text"]
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "pair.json"

            def run(**extra):
                file.write_text(json.dumps({"premise": a, "claim": b, **extra}))
                return self.invoke("check-transfer", str(file))

            result = run()
            self.assertTrue(replay(result["evidence"], a, b))
            self.assertEqual(result["decision"], "contradicted")
            self.assertFalse(result["verified"])
            self.assertEqual(run(captions=["bad", "bad"])["decision"], "defer")
            file.write_text(json.dumps({"premise": a, "claim": b, "captions": None}))
            with redirect_stderr(io.StringIO()):
                self.assertEqual(ssm.main(["check-transfer", str(file)]), 2)

    def test_no_intercept_or_scale_leak(self):
        rng = np.random.default_rng(59)
        x = rng.normal(size=(33, 9))
        y = np.sign(x[:, 0])
        z = x / np.sqrt(np.mean(x * x, 0))
        # Solve the dual normal equations independently.
        beta = z.T @ np.linalg.solve(z @ z.T + 3.3 * np.eye(33), y)
        np.testing.assert_allclose(x @ ridge(x, y), z @ beta, rtol=0, atol=1e-12)
        np.testing.assert_allclose(
            (2 * x) @ ridge(2 * x, y), z @ beta, rtol=0, atol=1e-12
        )
        for bad in (x * 0, x * np.nan):
            with self.assertRaises(ValueError):
                ridge(bad, y)
        with self.assertRaises(ValueError):
            ridge(x, y, float("nan"))

    def test_equivariance(self):
        p = gate(np.array([[-3.0], [0.0], [4.0]]), np.ones(1), 0.0)
        np.testing.assert_array_equal(p, [0, 0.5, 1])
        scores = np.array([[2.0, -1.0], [1.0, -5.0], [-2.0, 2.0]])
        np.testing.assert_array_equal(interpolate(scores, p), [-1.0, -2.0, -2.0])
        np.testing.assert_array_equal(interpolate(-scores, p), -interpolate(scores, p))
        np.testing.assert_array_equal(
            interpolate(scores[:, ::-1], 1 - p), interpolate(scores, p)
        )

    def test_unverified_fallback_and_model_contract(self):
        with (
            TemporaryDirectory() as tmp,
            patch.object(Selector, "__init__", return_value=None),
        ):
            root = Path(tmp)
            (root / "direction.npz").touch()
            self.assertIs(type(ssm._selector("auto", root)), Selector)
            np.savez(root / "q59-focus.npz", axis=np.ones(1024))
            with self.assertRaises(ValueError):
                ssm._selector("focus", root)
            np.savez(
                root / "q59-focus.npz",
                axis=np.ones(1024),
                offset=0.0,
                linear=np.zeros(9),
                pooled=np.zeros(9),
                experts=np.zeros((9, 2)),
            )
            for name in ("linear59", "focus"):
                model = ssm._selector(name, root)
                self.assertIsInstance(model, Focus)
                for reason in ("non-event", "near-match", "direction"):
                    with (
                        patch.object(
                            Selector,
                            "select",
                            return_value={
                                "reason": reason,
                                "verified": False,
                                "index": 1,
                            },
                        ),
                        patch(
                            "q59m_focus.features", return_value=np.ones(9)
                        ) as feature,
                    ):
                        out = model.select(np.ones(1024), {}, None, embeddings=None)
                        self.assertFalse(out["verified"])
                        self.assertEqual(out["fallback"], "q56")
                        self.assertEqual(out["index"], 1)
                        self.assertEqual(feature.call_count, int(reason == "direction"))

    def test_block_scores_and_seals(self):
        result = evaluate(FULL)
        self.assertEqual(result, load(FULL / "results.json"))
        self.assertEqual(result["ceiling"]["frozen"]["hits"], 484)
        self.assertEqual(
            result["arms"]["focus"]["direction"]["hits"]
            + result["arms"]["reverse_sign"]["direction"]["hits"],
            512,
        )
        self.assertEqual(result["arms"]["q56"]["fact"]["both_signs"], 147)
        self.assertEqual(result["order"]["family"], [210, 128])
        with (
            patch("q59m_results.sha", return_value=digest("changed")),
            self.assertRaisesRegex(ValueError, "drift"),
        ):
            evaluate(FULL)
