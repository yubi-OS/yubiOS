"""Offline beam and vector-feedback tests using only synthetic observations."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import numpy as np
import q54_beam_audit as audit
import torch
from q53_data import load, save, sha
from q54_decoder import BOS, EOS, Generator, decode
from q54_feedback import Beam, choose, main


class SelectionTests(unittest.TestCase):
    def test_direction_over_magnitude_and_stable_ties(self):
        x, y = np.eye(2, 1024)
        out = choose(
            3 * x,
            ["opposite", "near", "first", "tie"],
            [-100 * x, 100 * x + y, x, 9 * x],
        )
        self.assertEqual(out["caption"], "first")
        self.assertEqual(out["index"], 2)
        self.assertEqual(out["candidates"], 4)
        self.assertEqual(out["cosine"], 1.0)
        self.assertFalse(out["verified"])

    def test_reject_bad_alignment_and_embeddings(self):
        x = np.ones(1024)
        for query, items, candidates in (
            ([x, x], ["a"], [x]),
            (x, [], []),
            (x, ["a"] * 1024, x),
            (x, ["a", "b"], [x]),
            (x, ["a"], [np.ones(768)]),
            (x, ["a"], [np.zeros(1024)]),
            (x, ["a"], [np.full(1024, np.nan)]),
            (np.zeros(1024), ["a"], [x]),
        ):
            with self.assertRaises(ValueError):
                choose(query, items, candidates)


class BeamTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "synth.npz"
        vocab = [
            "<pad>",
            "<bos>",
            "<eos>",
            "red",
            "blue",
            "bird",
            "fox",
            "green",
            "wren",
            "cat",
            "dog",
        ]
        lexical = np.zeros((1024, len(vocab)), np.float32)
        lexical[0, 3], lexical[1, 4] = 1, 1
        weights = {
            k: np.zeros_like(v.numpy())
            for k, v in Generator(len(vocab)).state_dict().items()
        }
        weights["bias"][EOS] = 100
        np.savez(
            self.path, vocabulary=vocab, mean=np.zeros(1024), lexical=lexical, **weights
        )
        self.x, self.y = np.eye(2, 1024, dtype="<f4")
        self.beam = Beam(self.path)

    def test_singleton_agrees_with_greedy_strip_special_tokens(self):
        for x, answer in [(self.x, "Red"), (self.y, "Blue")]:
            self.assertEqual(self.beam(x, width=1), decode(self.path, x))
            output = self.beam(7 * x[None])
            self.assertEqual(output[0], answer)
            self.assertEqual(len(set(output)), 8)
            self.assertTrue(all(s and " " not in s and "<" not in s for s in output))

    def test_invalid_shape_or_width(self):
        for x in ([self.x, self.y], self.x[1:], np.zeros(1024), np.full(1024, np.inf)):
            with self.assertRaises(ValueError):
                self.beam(x)
        for width in (0, 33):
            with self.assertRaises(ValueError):
                self.beam(self.x, width=width)

    def test_terminal_score_unchanged_when_sibling_continues(self):
        # After two tokens, P(Red EOS)=.36, P(Blue bird)=.40.
        # Completing the second path lowers its score to .32, so Red wins.
        class Branches:
            def context(self, z, evidence):
                return z, evidence

            def __call__(self, prev, context, state):
                return prev[:, :, None], state

            def logits(self, hidden, prior):
                transitions = {
                    BOS: {3: 0.60, 4: 0.40},
                    3: {EOS: 0.60, 6: 0.40},
                    4: {5: 1.0},
                    5: {EOS: 0.80, 6: 0.20},
                    EOS: {6: 1.0},
                }
                values = torch.zeros(len(hidden), 11)
                for i, token in enumerate(hidden[:, 0].tolist()):
                    for j, p in transitions[token].items():
                        values[i, j] = p
                return values.log()

        self.beam.model = Branches()
        self.assertEqual(self.beam(self.x, width=2), ["Red", "Blue bird"])

    def test_cli_offline_by_default_and_opt_in_reranking(self):
        src = self.path.with_suffix(".f32")
        self.x.tofile(src)
        args = [str(src), "--weights", str(self.path)]
        with (
            patch("ssm_text.cloudflare") as live,
            redirect_stdout(io.StringIO()) as log,
        ):
            self.assertEqual(main(args), 0)
            live.assert_not_called()
            candidates = json.loads(log.getvalue())["candidates"]
            self.assertEqual(len(candidates), 8)
            self.assertEqual(candidates[0], "Red")
            live.return_value = [self.x if c == "Blue" else self.y for c in candidates]
            log.seek(0)
            log.truncate()
            self.assertEqual(main([*args, "--cloudflare"]), 0)
            live.assert_called_once_with(candidates)
            out = json.loads(log.getvalue())
            self.assertEqual(out["caption"], "Blue")
            self.assertFalse(out["verified"])


class ReportTests(unittest.TestCase):
    def test_distinct_populations_ceilings_and_rescues(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prompts = ["Cat.", "No cat."]
            save(root / "beam.json", [["No cat.", prompts]] * 192)
            save(root / "loop0.json", prompts)
            x, y = np.eye(2, 1024, dtype="<f4")
            np.stack([x, y]).tofile(root / "loop0.f32")
            sources = ["No cat."] * 127 + ["Cat."] + ["Bird."] * 64
            vectors = np.stack([y] * 128 + [x] * 64)
            with (
                patch.object(audit, "inputs", return_value=(sources, vectors)),
                redirect_stdout(io.StringIO()),
            ):
                audit.run(None, root)
            out = load(root / "feedback.json")
            self.assertEqual(out["chosen_sha"], sha(root / "chosen.json"))
            self.assertEqual((out["unique"], out["hypotheses"]), (2, 384))
            c = out["captions"]
            self.assertEqual((c["available"], c["rescued"], c["lost"]), (128, 127, 1))
            self.assertEqual(c["greedy"]["exact"], 1)
            self.assertEqual(c["feedback"]["exact"], 127)
            self.assertEqual(c["feedback"]["cue_changes"], 1)
            self.assertAlmostEqual(c["feedback"]["f1"], (127 + 4 / 5) / 128)
            self.assertEqual(c["beam"], c["feedback"])
            a = out["authored"]
            self.assertEqual(
                (a["n"], a["available"], a["feedback"]["exact"]), (64, 0, 0)
            )
            self.assertEqual(a["beam"]["cue_changes"], 64)
            self.assertEqual(a["feedback"]["cue_changes"], 0)
            self.assertAlmostEqual(a["mean_cosine"], 1.0)


if __name__ == "__main__":
    unittest.main()
