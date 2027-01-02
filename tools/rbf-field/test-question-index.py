"""Regression tests for the dispatched revision's Markdown evidence index."""

import runpy
import tempfile
import unittest
from pathlib import Path

checker = runpy.run_path(str(Path(__file__).with_name("check-reciprocal.py")))


class QuestionIndex(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "papers/data/rbf-field"
        self.root.mkdir(parents=True)
        self.audit = self.root / "QUESTION-AUDIT.md"
        self.flow = self.root / "DATAFLOW.md"
        self.math = self.root / "MATH.md"
        keys = [str(i) for i in range(1, 66)]
        for base in ("36", "51", "62", "64", "65"):
            keys.insert(keys.index(base) + 1, base + "b")
        keys.extend(["65c", "65d", "65e", "66", "66b", "66c", "66d"])
        keys.extend(["67a", "67b", "67c", "67d", "67e"])
        self.audit.write_text("".join(
            f"| {k}. Study | S0 | Outcome | [Evidence](MATH.md#transport) |\n"
            for k in keys
        ))
        self.flow.write_text("".join(f"### {k}. Study\n" for k in keys))
        self.math.write_text('<a id="transport"></a>\n' + "".join(
            f"## Q{k} · Study\n" for k in keys
        ))

    def check(self):
        checker["check_question_index"](self.root)

    def test_mixed_headings_and_anchored_plan(self):
        self.math.write_text(self.math.read_text() +
                             '### 1. Entropy\n<a id="q49-plan"></a>\n\n## Q49 · Original derivation\n')
        self.flow.write_text(self.flow.read_text().replace("### 65e.", "## Q65e ·"))
        self.check()

    def test_missing_suffix(self):
        self.audit.write_text(self.audit.read_text().replace("| 62b.", "| unnumbered."))
        with self.assertRaisesRegex(ValueError, "62b"):
            self.check()

    def test_grouped_heading_cannot_replace_separate_phases(self):
        s = self.flow.read_text().replace(
            "### 67a. Study\n### 67b. Study", "### Q67a and Q67b · Study"
        )
        self.flow.write_text(s)
        with self.assertRaisesRegex(ValueError, "DATAFLOW.md.*67a"):
            self.check()

    def test_missing_phase_in_all_three_files(self):
        for doc in (self.flow, self.math, self.audit):
            doc.write_text("".join(s for s in doc.read_text().splitlines(True) if "67e" not in s))
        with self.assertRaisesRegex(ValueError, "Missing questions.*67e"):
            self.check()

    def test_unindexed_question(self):
        self.flow.write_text(self.flow.read_text() + "## Q68 · Another question\n")
        with self.assertRaisesRegex(ValueError, "DATAFLOW.md"):
            self.check()

    def test_missing_primary_even_with_plan(self):
        self.math.write_text(self.math.read_text().replace(
            "## Q49 · Study", '<a id="q49-plan"></a>\n## Q49 · Original derivation'
        ))
        with self.assertRaisesRegex(ValueError, "MATH.md"):
            self.check()

    def test_duplicate_primary(self):
        self.flow.write_text(self.flow.read_text() + "### 65e. Duplicate\n")
        with self.assertRaisesRegex(ValueError, "DATAFLOW.md"):
            self.check()

    def test_broken_evidence_or_anchor(self):
        audit = self.audit.read_text()
        for target in ("missing.json", "MATH.md#missing", "MATH.md#", "MATH.md#transport%20"):
            with self.subTest(target=target):
                self.audit.write_text(audit.replace("MATH.md#transport", target, 1))
                with self.assertRaisesRegex(ValueError, "evidence"):
                    self.check()

    def test_unlinked_evidence(self):
        self.audit.write_text(self.audit.read_text().replace("[Evidence](MATH.md#transport)", "Missing", 1))
        with self.assertRaisesRegex(ValueError, "linked evidence"):
            self.check()


if __name__ == "__main__":
    unittest.main()
