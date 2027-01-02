"""Synthetic checks for the direct decoder. No model or corpus required."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch
from q54_decoder import (
    EOS,
    LIMIT,
    RIDGE,
    Generator,
    decode,
    lexical_fit,
    metrics,
    split,
)


class DecoderTests(unittest.TestCase):
    def test_deduplicated_split_and_normalized_overlap(self):
        data = {
            "train": [(1, "one", "one"), (2, "two", "one")],
            "trial": [(3, "three", "one")],
            "sick": [(4, "one", "four"), (5, "four", "three")],
        }
        self.assertEqual(split(data), (["one", "two"], ["four"]))
        data["sick"].append((6, "  THREE ", "four"))
        with self.assertRaisesRegex(ValueError, "normalized split overlap"):
            split(data)

    def test_ridge_leave_one_out_matches_explicit_refits(self):
        rng = np.random.default_rng(54)
        x = rng.normal(size=(8, 12))
        y = rng.integers(2, size=(8, 5))
        _, loo = lexical_fit(x - x.mean(0), y)
        for i in range(len(x)):
            keep = np.arange(len(x)) != i
            z = x[keep] - x[keep].mean(0)
            w = np.linalg.solve(
                z.T @ z + RIDGE * np.eye(z.shape[1]), z.T @ (y[keep] - y[keep].mean(0))
            )
            np.testing.assert_allclose(loo[i], (x[i] - x[keep].mean(0)) @ w, atol=1e-12)

    def test_multiset_f1_and_repetitions(self):
        score = metrics(["A cat.", "x x x"], ["a CAT .", "x x x x"], {"a CAT ."})
        self.assertEqual(score["exact"], 0)
        self.assertEqual(score["normalized"], 1)
        self.assertEqual(score["seen_in_train"], 1)
        self.assertEqual(score["repeated_trigram"], 1)
        self.assertAlmostEqual(score["mean_token_f1"], (1 + 6 / 7) / 2)

    def test_invalid_embeddings_rejected_before_loading(self):
        for x in (
            np.zeros(1024),
            np.empty((0, 1024)),
            np.ones(768),
            np.full(1024, np.inf),
            np.full(1024, np.nan),
        ):
            with self.assertRaises(ValueError):
                decode(None, x)

    def test_checkpoint_only_generation(self):
        vocab = ["<pad>", "<bos>", "<eos>", "cat", "dog"]
        lexical = np.zeros((1024, len(vocab)), dtype=np.float32)
        lexical[0, 3] = lexical[1, 4] = 1
        state = {
            k: np.zeros_like(v.numpy())
            for k, v in Generator(len(vocab)).state_dict().items()
        }
        # EOS wins except for the mandatory first token.
        state["bias"][EOS] = 100
        raw = np.eye(2, 1024)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "synthetic.npz"
            np.savez(p, vocabulary=vocab, lexical=lexical, mean=np.zeros(1024), **state)
            with torch.inference_mode():
                self.assertEqual(decode(p, raw), ["Cat", "Dog"])
                self.assertEqual(decode(p, 3 * raw[1]), ["Dog"])
            state["bias"][EOS] = -100
            np.savez(p, vocabulary=vocab, lexical=lexical, mean=np.zeros(1024), **state)
            self.assertEqual(len(decode(p, raw[0])[0].split()), LIMIT)


if __name__ == "__main__":
    unittest.main()
