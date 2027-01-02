"""Offline CLI contracts with a deterministic reader and actual EV02 codec."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import numpy as np
from grounded import fingerprint
from ssm_cli import main, run


class Stub:
    def __init__(self, slot=0):
        self.slot = slot

    def propose(self, x, bank):
        x /= np.linalg.norm(x)
        return {
            "slot": self.slot,
            "reader": "nearest",
            "confidence": 0.56,
            "margin": 0.01,
        }

    def readback(self, x, bank):
        return self.slot


class CLI(unittest.TestCase):
    def setUp(self):
        self.vector = np.arange(1024, dtype="<f4") / 1024
        self.request = {
            "events": [["Aya", "helped", "Bea"]],
            "vector": self.vector.tolist(),
            "bank": np.tile(self.vector, (1, 20, 1)).tolist(),
        }
        self.claim = {
            "event": "Report",
            "actor": "Aya",
            "verb": "helped",
            "patient": "Bea",
            "negative": False,
        }
        self.evidence = {
            "source": "case-01",
            "vector_sha256": fingerprint(self.vector),
            "claims": [self.claim],
        }

    def test_keys(self):
        stream = io.StringIO()
        data = json.dumps({"events": self.request["events"], "key_verbs": ["assisted"]})
        with patch("sys.stdin", io.StringIO(data)), redirect_stdout(stream):
            self.assertEqual(main(["keys"]), 0)
        (keys,) = json.loads(stream.getvalue())
        self.assertEqual(len(keys), 20)
        self.assertEqual(
            keys[:4],
            [
                "Aya assisted Bea",
                "Bea was assisted by Aya",
                "Bea assisted Aya",
                "Aya was assisted by Bea",
            ],
        )
        self.assertIn("the former assisted the latter", keys[4])
        self.assertIn("Bea was assisted by Aya", keys[14])

    def test_evidence_is_required(self):
        proposal = run("propose", self.request, Stub())
        self.assertEqual(proposal["candidate"], self.request["events"][0])
        self.assertEqual(proposal["status"], "unverified")
        self.assertEqual(proposal["vector_sha256"], self.evidence["vector_sha256"])
        self.assertNotIn("text", proposal)
        proof = run("verify", dict(self.request, evidence=self.evidence), Stub())
        self.assertEqual(proof["status"], "verified")
        self.assertEqual(proof["text"], "Report — Bea was helped by Aya.")
        rev = dict(self.claim, actor="Bea", patient="Aya")
        proof = run(
            "verify",
            dict(self.request, evidence=dict(self.evidence, claims=[rev])),
            Stub(1),
        )
        self.assertEqual(proof["text"], "Report — Aya was helped by Bea.")

    def test_unsupported_and_replay(self):
        rev = dict(self.claim, actor="Bea", patient="Aya")
        variants = [
            (None, "missing"),
            ({}, "invalid"),
            (dict(self.evidence, claims=[]), "unknown"),
            (dict(self.evidence, claims=[self.claim, rev]), "conflict"),
            (dict(self.evidence, source=""), "invalid"),
        ]
        variants.extend(
            (dict(self.evidence, claims=[other]), "no")
            for other in [
                rev,
                dict(self.claim, verb="assisted"),
                dict(self.claim, negative=True),
                dict(self.claim, event="Other"),
            ]
        )
        for evidence, status in variants:
            with self.subTest(status=status):
                proof = run("verify", dict(self.request, evidence=evidence), Stub())
                self.assertEqual(proof["status"], status)
                self.assertNotIn("text", proof)
        changed = dict(
            self.request, vector=(self.vector * 2).tolist(), evidence=self.evidence
        )
        result = run("verify", changed, Stub())
        self.assertEqual(result["status"], "invalid")
        self.assertNotIn("text", result)

    def test_receiver_is_separate(self):
        proposal = run("propose", self.request, Stub())
        received = run("readback", self.request, Stub(1))
        self.assertNotEqual(proposal["slot"], received["slot"])
        self.assertEqual(received["candidate"], ["Bea", "helped", "Aya"])
        self.assertNotIn("text", received)
        for key in ["slot", "evidence", "sender", "status", "text"]:
            with self.assertRaises(ValueError):
                run("readback", {**self.request, key: 0}, Stub())

    def test_invalid_inputs_and_ties(self):
        for mode in ("propose", "verify", "readback"):
            tied = run(mode, self.request, Stub(-1))
            self.assertEqual(tied["status"], "abstain")
            self.assertNotIn("text", tied)
        for fields in [
            {"events": [["Aya", "called", "aya"]]},
            {"vector": [0] * 1024},
            {"vector": [float("nan")] * 1024},
            {"bank": []},
            {"vector": [1] * 1023},
            {"events": [["Aya", "helped", "Bea"], ["Bea", "helped", "Aya"]]},
        ]:
            with self.assertRaises(ValueError):
                run("propose", {**self.request, **fields}, Stub())
        with self.assertRaises(ValueError):
            run("verify", dict(self.request, evidence=self.evidence), Stub(2))

    def test_duplicate_json(self):
        with (
            patch("sys.stdin", io.StringIO('{"events":[],"events":[]}')),
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(main(["keys"]), 2)

    def test_json_pipeline(self):
        # Exercise the CLI with real serialized floats and the packet round trip.
        def call(mode, data, slot):
            stream = io.StringIO()
            with (
                patch("ssm_cli.load_reader", return_value=Stub(slot)),
                patch("sys.stdin", io.StringIO(json.dumps(data))),
                redirect_stdout(stream),
            ):
                self.assertEqual(main([mode, "-", "--weights", "reader.npz"]), 0)
            return json.loads(stream.getvalue())

        observed = call("propose", self.request, 0)
        self.assertEqual(observed["vector_sha256"], self.evidence["vector_sha256"])
        record = call("verify", dict(self.request, evidence=self.evidence), 0)
        self.assertEqual(record["text"], "Report — Bea was helped by Aya.")
        readback = call(
            "readback", dict(self.request, vector=self.vector[::-1].tolist()), 1
        )
        self.assertNotEqual(record["slot"], readback["slot"])
        self.assertEqual(readback["status"], "readback")

    def test_text_adapter(self):
        from ssm_text import process

        calls = []

        def embed(texts):
            calls.append(texts)
            return np.tile(self.vector, (len(texts), 1))

        data = {
            "observation": "Aya helped Bea.",
            "events": self.request["events"],
            "record": {
                "observation": "Aya helped Bea.",
                "source": "case-01",
                "claims": [self.claim],
            },
        }
        result = process(data, Stub(), embed)
        self.assertTrue(result["preserved"])
        self.assertEqual([len(t) for t in calls], [21, 1])
        self.assertEqual(calls[-1], ["Report — Bea was helped by Aya."])
        self.assertNotIn("case-01", str(calls))
        calls.clear()
        self.assertEqual(process(data, Stub(1), embed)["status"], "no")
        self.assertEqual(len(calls), 1)
        with self.assertRaises(ValueError):
            process(dict(data, observation="Bea helped Aya."), Stub(), embed)
        self.assertEqual(len(calls), 1)

    def test_default_nearest_policy(self):
        from q52_model import Reader
        from ssm_cli import NearestReader

        base = Reader.__new__(Reader)
        reader = NearestReader(base)
        self.assertEqual(reader.readback, base.readback)
        x, y = np.eye(2, 1024)
        bank = np.tile(y, (1, 20, 1))
        bank[0, 4:8] = x
        bank[0, 12:16] = x
        self.assertEqual(reader.propose(x, bank)["reader"], "nearest")
        self.assertEqual(reader.propose(x + y, bank)["slot"], -1)
        vectors = [x, x, y]
        a = reader.acquire(vectors, bank, 2)
        self.assertEqual(a["checks"], [0, 2])
        self.assertEqual(a["slots"], [0, 0, 1])
        self.assertEqual(a["switched"], [False] * 3)
        self.assertEqual(
            reader.acquire(vectors, bank, 2, [20, 10, 5])["checks"], [2, 1]
        )
        for ranks in [[1, 1, 3], [1, 2], [0, 1, float("nan")], ["1", "2", "3"]]:
            with self.assertRaises(ValueError):
                reader.acquire(vectors, bank, 2, ranks)
        for budget in [True, 4, -1]:
            with self.assertRaises(ValueError):
                reader.acquire(vectors, bank, budget)
        with self.assertRaises(ValueError):
            reader.acquire([x, 0 * x], bank, 1)

    def test_selector_requires_opt_in(self):
        import ssm_text
        from ssm_cli import NearestReader

        for flag in [[], ["--experimental-selector"]]:
            with (
                patch("q52_model.Reader") as model,
                patch("ssm_cli.run", return_value={}) as process,
                patch("sys.stdin", io.StringIO("{}")),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(
                    main(["propose", "-", "--weights", "reader.npz", *flag]), 0
                )
                actual = process.call_args.args[2]
                self.assertEqual(actual is model.return_value, bool(flag))
                if not flag:
                    self.assertIsInstance(actual, NearestReader)
            with (
                patch("q52_model.Reader") as model,
                patch("ssm_text.process", return_value={}) as process,
                patch("pathlib.Path.read_text", return_value="{}"),
                patch("sys.argv", ["ssm_text.py", "query.json", "--cloudflare", *flag]),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(ssm_text.main(), 0)
                actual = process.call_args.args[1]
                self.assertEqual(actual is model.return_value, bool(flag))
                if not flag:
                    self.assertIsInstance(actual, NearestReader)
