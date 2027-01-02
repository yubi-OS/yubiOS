"""Q53 CLI tests with small in-memory weights and synthetic vectors only."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock

import numpy as np
from q53_model import design, features, judge
from ssm_infer import MAX_BYTES, MAX_CHARS, MAX_PASSAGES, TIE, main, process


def vec(x=1, y=0):
    return [x, y] + [0] * 1022


def weights():
    # A tiny deterministic network using the actual hybrid design and forward pass.
    z, t = design(features(["A cup."], ["A jug."], [vec()], [vec(0, 1)]), "hybrid")
    w = {
        "zm": np.zeros(z.shape[1]),
        "zs": np.ones(z.shape[1]),
        "tm": np.zeros(t.shape[1]),
        "ts": np.ones(t.shape[1]),
        "wz": np.zeros((z.shape[1], 1)),
        "bz": np.zeros(1),
        "w1": np.zeros((1 + t.shape[1], 1)),
        "b1": np.zeros(1),
        "w2": np.array([[3, -3, 0, 1]]),
        "b2": np.array([0, 0, 1, 0]),
        "cut": np.array(0.5),
        "temperature": np.array(1.0),
    }
    w["wz"][0, 0] = 2
    w["w1"][0, 0] = 3
    return w


class InferenceTests(unittest.TestCase):
    def setUp(self):
        self.w = weights()
        self.text = {"claim": "The cup is empty.", "passage": "The cup is full."}
        self.query = {**self.text, "vectors": [vec(), vec(0, 1)]}

    def test_pair_direction_and_status(self):
        out = process(self.query, self.w)
        row = out["candidates"][0]
        result = judge(
            self.text["passage"], self.text["claim"], vec(0, 1), vec(), self.w
        )
        self.assertEqual({k: row[k] for k in result}, result)
        self.assertEqual(out["decision"], "supported")
        self.assertEqual(
            process({**self.query, "vectors": [vec(0, 1), vec()]}, self.w)["decision"],
            "contradicted",
        )
        for obj in [out, row]:
            self.assertFalse(obj["verified"])
            self.assertEqual(obj["status"], "estimate")

    def test_rank_by_cosine_not_length(self):
        passages = ["One.", "Two.", "Three.", "Four."]
        out = process(
            {
                "claim": "One.",
                "passages": passages,
                "vectors": [vec(10), vec(-1), vec(1), vec(0, 1), vec(300, 400)],
            },
            self.w,
        )
        self.assertEqual(out["passage_index"], 1)
        self.assertEqual([r["passage_index"] for r in out["candidates"]], [1, 3, 2])
        self.assertEqual(
            [r["passage"] for r in out["candidates"]], ["Two.", "Four.", "Three."]
        )
        np.testing.assert_allclose(
            [r["cosine"] for r in out["candidates"]], [1, 0.6, 0]
        )

    def test_unknown_and_abstention_are_distinct(self):
        query = {**self.query, "vectors": [vec(), vec()]}
        self.assertEqual(process(query, self.w)["decision"], "unknown")
        out = process(query, {**self.w, "cut": 0.99})
        self.assertEqual(out["decision"], "abstain")
        self.assertEqual(out["reason"], "below_cut")
        self.assertEqual(out["candidates"][0]["prediction"], "unknown")

    def test_ambiguous_passages(self):
        for d in [0, TIE / 2]:
            out = process(
                {
                    "claim": "One.",
                    "passages": ["Two.", "Three."],
                    "vectors": [vec(), vec(0, 1), vec(d, 1)],
                },
                self.w,
            )
            self.assertIsNone(out["passage_index"])
            self.assertEqual(out["decision"], "abstain")
            self.assertEqual(out["reason"], "retrieval_tie")
            self.assertEqual(len(out["candidates"]), 2)

    def test_external_embedding_is_explicit(self):
        fn = Mock(return_value=np.asarray(self.query["vectors"]))
        with self.assertRaises(ValueError):
            process(self.text, self.w)
        for invalid in [
            self.query,
            dict(self.text, claim=""),
            dict(self.text, label="supported"),
        ]:
            with self.assertRaises(ValueError):
                process(invalid, self.w, fn)
        fn.assert_not_called()
        self.assertEqual(process(self.text, self.w, fn), process(self.query, self.w))
        fn.assert_called_once_with([self.text["claim"], self.text["passage"]])
        with self.assertRaises(ValueError):
            process(self.text, self.w, lambda _: [vec()])

    def test_invalid_schema_and_vectors(self):
        for data in [
            None,
            {},
            self.text,
            dict(self.query, passage=["list"]),
            dict(self.query, claim=""),
            dict(self.query, claim="a" * (MAX_CHARS + 1)),
            dict(self.query, passages=["Two."]),
            dict(self.query, status="verified"),
            {"claim": "One", "passages": ["B"] * (MAX_PASSAGES + 1), "vectors": []},
            {"claim": "One", "passages": ["Z" * MAX_CHARS] * 9, "vectors": []},
        ]:
            with self.assertRaises(ValueError):
                process(data, self.w)
        for z in [
            [],
            [vec()],
            [vec(), vec()[:-1]],
            [vec(), vec(0, 0)],
            [vec(True), vec()],
            [vec("2"), vec()],
            [vec(float("nan")), vec()],
            [vec(), vec(float("inf"))],
            [vec(1e300), vec()],
        ]:
            with self.assertRaises(ValueError):
                process(dict(self.query, vectors=z), self.w)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            file, model = Path(root) / "query.json", Path(root) / "hybrid.npz"
            np.savez(model, **self.w)
            argv = [str(file), "--weights", str(model)]
            file.write_text(json.dumps(self.query))
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(argv), 0)
            self.assertEqual(json.loads(out.getvalue()), process(self.query, self.w))
            for payload in ['{"claim":"A","claim":"B"}', " " * (MAX_BYTES + 1)]:
                file.write_text(payload)
                with redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(main(argv), 2)
                self.assertEqual(json.loads(err.getvalue())["status"], "error")
            file.write_text(json.dumps(self.query))
            np.savez(model, unsafe=np.array([None], dtype=object))
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(argv), 2)


if __name__ == "__main__":
    unittest.main()
