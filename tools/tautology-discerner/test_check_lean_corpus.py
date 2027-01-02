"""Regressions for the source/Lean boundary in the statement corpus."""

import json
import tempfile
import unittest
from pathlib import Path

import check_lean_corpus as corpus
import check_lean_axioms as axioms


class StatementCorpus(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        folder = self.root / "papers/data/lean"
        folder.mkdir(parents=True)
        self.source = folder / "Example.lean"
        text = "namespace Example\ntheorem eq : True := by trivial\nend Example\n"
        self.source.write_text(text, encoding="utf-8")
        self.path = folder / "example-scope.json"
        self.pin = {
            "name": "Example.eq",
            "status": "lean-proved",
            "statement_sha256": corpus.pins.extract_theorems(text)["eq"]["sha256"],
        }
        self.helper = {
            "name": "Example.Tree.brecOn.eq",
            "status": "lean-generated",
            "origin": "Recursion equation for Tree",
        }

    def write(self, *entries):
        manifest = {"lean_file": "papers/data/lean/Example.lean", "theorems": entries}
        self.path.write_text(json.dumps(manifest), encoding="utf-8")

    def test_generated_equation_cannot_consume_same_leaf_source_pin(self):
        self.write(self.helper, self.pin)
        self.assertEqual(corpus.read_corpus(self.root), ([("Example.eq", ": True")], 1))
        names = {self.pin["name"], self.helper["name"]}
        self.assertFalse(axioms._require_coverage(self.path, names))
        self.assertTrue(axioms._require_coverage(self.path, {self.pin["name"]}))

    def test_source_cannot_disappear_or_masquerade_as_generated(self):
        for entries in (
            [self.helper],
            [self.helper, dict(self.helper, name="Example.eq")],
            [self.helper, dict(self.pin, name="Example.missing")],
            [self.helper, dict(self.pin, statement_sha256="0" * 64)],
            [self.helper, {k: v for k, v in self.pin.items() if k != "statement_sha256"}],
        ):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                self.write(*entries)
                corpus.read_corpus(self.root)

    def test_reject_ambiguous_metadata(self):
        for extra in (
            self.helper,
            self.pin,
            dict(self.helper, name="Example.f", status="unknown"),
            dict(self.helper, name="Example.f", origin=" "),
            dict(self.helper, name="Example.f", statement_sha256="0" * 64),
        ):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.write(self.helper, self.pin, extra)
                corpus.read_corpus(self.root)
