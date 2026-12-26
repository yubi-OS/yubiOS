"""Exercise Q56 CLI dispatch, single-endpoint selection and source transport offline."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
import ssm
from q55b_generate import parse


class Runtime56(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.model = self.root / "direction.npz"
        self.model.touch()
        self.bank = self.root / "generated.json"
        self.a, self.b = np.eye(2, 1024, dtype="<f4")
        self.x, self.y = self.root / "x.f32", self.root / "y.f32"
        self.a.tofile(self.x)
        self.b.tofile(self.y)
        self.texts = ["Aria sent 3 maps to Zane.", "Zane sent 3 maps to Aria."]
        self.bank.write_text(json.dumps(self.texts))
        np.stack([self.a, self.b]).tofile(self.bank.with_suffix(".f32"))
        self.proposal = {
            "route": "event",
            "options": [{"text": t, "frame": parse(t)} for t in self.texts],
        }
        self.weights = ["--weights", self.root]
        self.feedback = [*self.weights, "--cache", self.bank]
        self.generator = Mock()
        self.generator.propose.return_value = self.proposal
        self.selector = Mock()
        self.selector.select.side_effect = self.pick_second
        self.factory = Mock(return_value=self.selector)
        for item in (
            patch("q55b_generate.Generator", return_value=self.generator),
            patch.dict(
                sys.modules, {"q56_select": SimpleNamespace(Selector=self.factory)}
            ),
            patch("ssm_text.cloudflare", side_effect=AssertionError("live call")),
        ):
            item.start()
            self.addCleanup(item.stop)

    @staticmethod
    def pick_second(row, proposal, vectors):
        """A selector that disagrees with cosine on the first endpoint only."""
        return {
            "route": proposal["route"],
            "index": 1,
            "caption": proposal["options"][1]["text"],
            "frame": proposal["options"][1]["frame"],
            "cosine": float(vectors[1] @ row),
            "selector": "q56",
            "verified": False,
        }

    def call(self, *args, error=None):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = ssm.main([str(a) for a in args])
        if error:
            self.assertEqual(status, 2)
            self.assertIn(error, err.getvalue())
            self.assertFalse(out.getvalue())
            return
        self.assertEqual(status, 0, err.getvalue())
        if out.getvalue():
            return json.loads(out.getvalue())

    def test_same_candidates_auto_and_explicit_modes(self):
        a = self.call("decode", self.x, *self.weights)
        self.assertIsNone(a["selected"])
        b = self.call("decode", self.x, *self.feedback, "--selector", "cosine")
        self.factory.assert_not_called()
        c = self.call("decode", self.x, *self.feedback)
        self.factory.assert_called_once_with(self.root)
        d = self.call("decode", self.x, *self.feedback, "--selector", "q56")
        for returned in (a, b, c, d):
            self.assertEqual(returned["options"], self.proposal["options"])
            self.assertFalse(returned["verified"])
        self.assertEqual(c, d)
        self.assertEqual(b["selected"]["index"], 0)
        self.assertEqual(b["selected"]["selector"], "cosine")
        self.assertEqual(c["selected"]["index"], 1)
        self.assertEqual(c["selected"]["selector"], "q56")
        self.assertEqual(self.generator.propose.call_count, 4)

    def test_missing_and_invalid_weights(self):
        self.call("decode", self.x, *self.weights, "--selector", "q56", error="--cache")
        self.factory.side_effect = ValueError("damaged weights")
        self.call("decode", self.x, *self.feedback, error="damaged weights")
        self.model.unlink()
        args = ("judge", self.x, self.y, *self.feedback)
        self.call(*args, "--selector", "q56", error="direction.npz")
        self.assertEqual(self.call(*args), self.call(*args, "--selector", "cosine"))
        self.selector.select.assert_not_called()

    def test_judge_independent_and_gate_on_selected_cosine(self):
        args = ("judge", self.x, self.y, *self.feedback)
        result = self.call(*args, "--selector", "q56")
        self.assertEqual(result["decision"], "supported")
        self.assertFalse(result["verified"])
        self.factory.assert_called_once_with(self.root)
        calls = self.selector.select.call_args_list
        self.assertEqual(len(calls), 2)
        for call, row in zip(calls, [self.a, self.b], strict=True):
            x, p, vectors = call.args
            np.testing.assert_array_equal(x, row)
            self.assertEqual(p, self.proposal)
            np.testing.assert_array_equal(vectors, [self.a, self.b])
        guard = self.call(*args, "--conservative")
        self.assertEqual(guard["decision"], "abstain")
        self.assertEqual(guard["premise"]["selected"]["cosine"], 0)
        self.assertEqual(guard["claim"]["selected"]["cosine"], 1)
        same = self.call("judge", self.y, self.y, *self.feedback, "--conservative")
        self.assertEqual(same["decision"], "supported")
        base = self.call(*args, "--conservative", "--selector", "cosine")
        self.assertEqual(base["decision"], "unknown")

    def test_invalid_choice_fails_closed(self):
        for edit, message in [
            ({"index": -1}, "candidate"),
            ({"caption": "injected"}, "candidate"),
            ({"frame": parse(self.texts[0])}, "candidate"),
            ({"verified": True}, "candidate"),
            ({"cosine": 1.0}, "cosine"),
        ]:
            with self.subTest(edit=edit):

                def modify(*args, edit=edit):
                    return {**self.pick_second(*args), **edit}

                self.selector.select.side_effect = modify
                self.call("decode", self.x, *self.feedback, error=message)

    def test_exact_packet_and_source_reader_bypass_selector(self):
        src, pkt = self.root / "text.txt", self.root / "data.ssm"
        src.write_text(self.texts[0])
        self.call("pack", src, pkt, "--embedding", self.x)
        txt, vec = self.root / "out.txt", self.root / "out.f32"
        self.call("unpack", pkt, txt, vec)
        self.assertEqual(
            (txt.read_bytes(), vec.read_bytes()),
            (src.read_bytes(), self.x.read_bytes()),
        )
        pair, stored = self.root / "pair.json", self.root / "data.sse"
        pair.write_text(
            json.dumps(dict(zip(("passage", "claim"), self.texts, strict=True)))
        )
        self.call("write", pair, stored, "--cache", self.bank)
        self.assertEqual(self.call("read", stored, "--events")["decision"], "unknown")
        self.factory.assert_not_called()
        self.generator.propose.assert_not_called()


class DirectionIntegration(unittest.TestCase):
    def test_real_reranking_score_does_not_open_conservative_gate(self):
        from q55_frames import PEOPLE
        from q56_select import Selector

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # The first vector is closer, but the role axis favors the second claim.
            x, y = np.eye(2, 1024, dtype="<f4")
            names = ["Aria sent 3 maps to Zane.", "Zane sent 3 maps to Aria."]
            cache = root / "candidates.json"
            cache.write_text(json.dumps(names))
            vectors = [c * x + np.sqrt(1 - c**2) * y for c in (0.98, 0.96)]
            np.array(vectors, dtype="<f4").tofile(cache.with_suffix(".f32"))
            axes = np.zeros((2, 1024, len(PEOPLE)))
            axes[0, 0, PEOPLE.index("Aria")] = -1
            axes[0, 0, PEOPLE.index("Zane")] = 1
            np.savez(
                root / "direction.npz",
                people=PEOPLE,
                mean=np.zeros(1024),
                voice=np.zeros(1024),
                offset=0.0,
                axes=axes,
            )
            generator = Mock()
            generator.propose.return_value = {
                "route": "event",
                "options": [{"text": s, "frame": parse(s)} for s in names],
            }
            result = ssm.judge(
                x,
                x,
                generator,
                ssm.Embeddings(cache, False),
                root,
                conservative=True,
                selector=Selector(root),
            )
            selected = result["premise"]["selected"]
            self.assertEqual(selected["cosine_index"], 0)
            self.assertEqual(selected["index"], 1)
            self.assertEqual(selected["frame"]["actor"], "Zane")
            self.assertAlmostEqual(selected["cosine"], 0.96)
            self.assertGreater(selected["ranking_score"], 1)
            self.assertEqual(result["decision"], "abstain")
