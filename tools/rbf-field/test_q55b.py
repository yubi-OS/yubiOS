"""Grammatical correctness, split isolation and operational controls."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
from q55_frames import PAST, fact
from q55b_generate import parse, phrase
from q55b_reference import blind, corrected, training
from ssm import main
from ssm_pair import write_pair


class RevisionTests(unittest.TestCase):
    def test_all_forms(self):
        participles = {
            "send": "sent",
            "mail": "mailed",
            "give": "given",
            "show": "shown",
            "lend": "lent",
            "sell": "sold",
        }
        for action in PAST:
            for negative in (False, True):
                frame = {
                    "actor": "Iris",
                    "recipient": "Omar",
                    "verb": action,
                    "negative": negative,
                    "item": "maps",
                    "count": 10,
                }
                for form in ("active", "passive", "recipient", "dative"):
                    for spelled in (True, False):
                        text = phrase(frame, form, spelled)
                        if form in ("passive", "recipient"):
                            self.assertIn(" " + participles[action] + " ", text)
                        self.assertEqual(parse(text), frame)
        self.assertIsNone(parse("4 maps were gave to Omar by Iris."))
        self.assertIsNone(parse("Omar was showed 3 maps by Iris."))

    def test_holdout(self):
        bank = training()
        used = {frozenset((r["actor"], r["recipient"])) for r in bank.values()}
        for r in corrected() + blind():
            self.assertNotIn(frozenset((r["actor"], r["recipient"])), used)
            self.assertNotIn(r["text"], bank)
        for row in corrected():
            self.assertEqual(parse(row["text"]), fact(row))

    def test_cli_sources(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "packet.sse"
            p = "5 maps were given to Omar by Iris."
            for h, label in [
                ("Iris gave Omar five maps.", "supported"),
                ("Iris did not give 5 maps to Omar.", "contradicted"),
                ("Omar gave Iris five maps.", "unknown"),
                ("It was done.", "abstain"),
            ]:
                f.write_bytes(
                    write_pair(p, h, {s: np.ones(1024, dtype="<f4") for s in (p, h)})
                )
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(main(["read", str(f), "--events"]), 0)
                result = json.loads(output.getvalue())
                self.assertEqual(result["decision"], label)
                self.assertFalse(result["verified"])
