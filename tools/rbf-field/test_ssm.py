"""Offline integration tests for the unified Q55 command line."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import ssm
from q55_frames import VALUES
from q55b_generate import Generator
from ssm_pair import read_pair


class TestRuntime(unittest.TestCase):
    def setUp(self):
        # Cached inference and transport must work without a service, even
        # if a new reader tries to bypass the optional embedding adapter.
        for lookup in (
            "socket.getaddrinfo",
            "socket.socket.connect",
            "socket.socket.connect_ex",
        ):
            guard = self.enterContext(patch(lookup, side_effect=AssertionError(lookup)))
            self.addCleanup(guard.assert_not_called)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.a, self.b, self.c = np.eye(3, 1024, dtype="<f4")
        self.a.tofile(self.root / "a.f32")
        self.b.tofile(self.root / "b.f32")
        self.cache = self.root / "cache.json"
        d = sum(map(len, VALUES))
        # Route to the event head and vary only polarity with the second input.
        offset = np.hstack(
            [np.eye(1, len(v), int(i == 1)).ravel() for i, v in enumerate(VALUES)]
        )
        w = np.zeros((1024, d))
        w[1, -4:-2] = (-1, 1)
        np.savez(
            self.root / "event.npz",
            event_mean=np.zeros(1024),
            event_weights=w,
            event_offset=offset,
            route_mean=np.zeros(1024),
            route_weights=np.zeros((1024, 3)),
            route_offset=np.array([1.0, 0, 0]),
        )
        np.savez(
            self.root / "roles.npz",
            mean=np.zeros(1024),
            weights=w,
            offset=offset,
            centers=np.zeros((16, 1024)),
            axes=np.zeros((16, 1024)),
            bias=np.arange(16, 0, -1),
        )
        self.model = Generator(self.root)

    def write_cache(self, bank):
        self.cache.write_text(json.dumps(list(bank)))
        np.stack(list(bank.values())).astype("<f4").tofile(
            self.cache.with_suffix(".f32")
        )

    def command(self, *args, expected=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = ssm.main(list(map(str, args)))
        self.assertEqual(status, expected, err.getvalue())
        return json.loads(out.getvalue()) if out.getvalue() else None

    def test_proposal_only(self):
        with patch("ssm_text.cloudflare") as live:
            result = self.command("decode", self.root / "a.f32", "--weights", self.root)
            live.assert_not_called()
        self.assertIsNone(result["selected"])
        self.assertFalse(result["verified"])
        self.assertEqual(len(result["options"]), 9)
        self.assertEqual(result["route"], "event")

    def test_cached_bare_judgment(self):
        options = [self.model.propose(x)["options"] for x in (self.a, self.b)]
        bank = {o["text"]: self.c for group in options for o in group}
        for group, x in zip(options, (self.a, self.b), strict=True):
            bank[group[1]["text"]] = x
        self.write_cache(dict(reversed(list(bank.items()))))
        with patch("ssm_text.cloudflare") as live:
            result = self.command(
                "judge",
                self.root / "a.f32",
                self.root / "b.f32",
                "--weights",
                self.root,
                "--cache",
                self.cache,
            )
            live.assert_not_called()
        self.assertEqual(result["premise"]["selected"]["index"], 1)
        self.assertEqual(result["claim"]["selected"]["index"], 1)
        self.assertFalse(result["verified"])
        self.assertFalse(result["claim"]["selected"]["verified"])
        self.assertEqual(result["decision"], "contradicted")
        self.assertEqual(result["reader"], "event")
        self.assertEqual(result["evidence"]["witnesses"], {"false": 2})

    def test_cache_cannot_inject_options_or_trigger_live_call(self):
        self.write_cache({"outside": self.a})
        with patch("ssm_text.cloudflare") as live:
            self.command(
                "decode",
                self.root / "a.f32",
                "--weights",
                self.root,
                "--cache",
                self.cache,
                expected=2,
            )
            live.assert_not_called()

    def test_vector_feedback_explicit(self):
        opts = [o["text"] for o in self.model.propose(self.a)["options"]]
        rows = [self.c.tolist()] * len(opts)
        rows[1] = self.a.tolist()
        reply = json.dumps({"success": True, "result": {"data": rows}}).encode()
        with (
            patch.dict(
                "os.environ",
                CLOUDFLARE_ACCOUNT_ID="example",
                CLOUDFLARE_API_TOKEN="dummy",
            ),
            patch("ssm_text.urlopen", return_value=io.BytesIO(reply)) as live,
        ):
            result = self.command(
                "decode", self.root / "a.f32", "--weights", self.root, "--cloudflare"
            )
        live.assert_called_once()
        request = live.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://api.cloudflare.com/client/v4/accounts/example/ai/run/@cf/baai/bge-m3",
        )
        self.assertEqual(json.loads(request.data), {"text": opts, "pooling": "cls"})
        self.assertEqual(result["selected"]["caption"], opts[1])

    def test_learned_path_requests_only_selected_windows(self):
        p, h = "It was late. The clock struck.", "The clock struck."
        model = Mock()
        model.propose.side_effect = [
            {"route": "prose", "options": [{"text": item, "frame": None}]}
            for item in (p, h)
        ]
        self.write_cache(
            {p: self.a, h: self.b, "It was late.": self.c, "other": self.c}
        )
        cache = ssm.Embeddings(self.cache, False)
        np.savez(self.root / "contrast.npz", test=np.zeros(1))
        with (
            patch("ssm.load_weights"),
            patch(
                "ssm.classify",
                return_value={"prediction": "supported", "verified": False},
            ) as classify,
        ):
            result = ssm.judge(self.a, self.b, model, cache, self.root)
        self.assertEqual(set(classify.call_args.args[2]), {p, h, "It was late."})
        self.assertEqual(result["reader"], "learned")
        self.assertEqual(result["decision"], "supported")
        self.assertFalse(result["verified"])

    def test_exact_transport(self):
        text = self.root / "source.txt"
        frame = self.root / "source.ssm"
        text.write_bytes("Two letters.\r\nβ".encode())
        self.command("pack", text, frame, "--embedding", self.root / "a.f32")
        self.command("unpack", frame, self.root / "out.txt", self.root / "out.f32")
        self.assertEqual((self.root / "out.txt").read_bytes(), text.read_bytes())
        self.assertEqual((self.root / "out.f32").read_bytes(), self.a.tobytes())

    def test_source_pair(self):
        pair = self.root / "pair.json"
        frame = self.root / "pair.sse"
        p, h = "First. Second.", "First."
        pair.write_text(json.dumps({"passage": p, "claim": h}))
        self.write_cache({p: self.a, h: self.b, "Second.": self.c})
        self.command("write", pair, frame, "--cache", self.cache)
        x, y, bank = read_pair(frame.read_bytes())
        self.assertEqual((x, y), (p, h))
        self.assertEqual(bank["Second."].tobytes(), self.c.tobytes())
        self.command("write", pair, frame, "--cache", self.cache, expected=2)
        np.savez(self.root / "contrast.npz", test=np.zeros(1))
        with (
            patch("ssm_pair.load_weights"),
            patch(
                "ssm_pair.classify",
                return_value={"prediction": "unknown", "verified": False},
            ),
        ):
            result = self.command("read", frame, "--weights", self.root)
        self.assertEqual(result["decision"], "unknown")
        self.assertEqual(result["passage"], p)

    def test_malformed_cache(self):
        self.write_cache({"one": self.a, "two": self.b})
        self.cache.write_text('["one","one"]')
        with self.assertRaises(ValueError):
            ssm.Embeddings(self.cache, False)
        self.cache.write_text('["one"]')
        with self.assertRaises(ValueError):
            ssm.Embeddings(self.cache, False)
        for x in (np.zeros(1024), np.full(1024, np.nan)):
            self.write_cache({"one": x})
            with self.assertRaises(ValueError):
                ssm.Embeddings(self.cache, False)

    def test_invalid_live_shape(self):
        with (
            patch("ssm_text.cloudflare", return_value=[]),
            self.assertRaises(ValueError),
        ):
            ssm.Embeddings(None, True).get(["one"])


if __name__ == "__main__":
    unittest.main()
