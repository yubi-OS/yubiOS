"""Public controls for Q46 passive replication."""

from pathlib import Path
import os
import unittest
import numpy as np
from q45_freeze import load
from q46_model import historical
from passive_data import N, block, check
from passive_freeze import OUT, READERS, checked_scores, keys_for, schedule, archive
from passive_audit import parse, summarize, compare, classify


class TestControls(unittest.TestCase):
    def test_new_panel(self):
        check()
        seen = set()
        for i in range(N):
            rows, b, source, state = block(i)
            self.assertEqual(len(source), 96)
            self.assertEqual(state.count("single"), 8)
            self.assertEqual(len(b["visible"]), 10)
            for t, (a, v, c) in enumerate(b["events"]):
                self.assertEqual(b["events"][t ^ 1], (c, v, a))
                for form in range(2):
                    for name in ("returns", "alternate"):
                        s = rows[name][2 * t + form]
                        self.assertNotIn(s, seen)
                        seen.add(s)
                        self.assertEqual(parse(s, name), ((a, v, c), form))

    def test_malformed(self):
        for s in (
            "Report — Eva was greeted Ben.",
            "Report — Eva was greeted from Ben.",
            "Eva greeted Ben.",
        ):
            with self.assertRaises(ValueError):
                parse(s, "returns")

    def test_paired(self):
        values = np.array([[0, 1], [0, 1], [3, 3], [2, 3]])
        self.assertEqual(compare(np.arange(4), values), [4, 1, 2, 2, 1])
        self.assertEqual(
            classify(np.arange(4), values[:, 0]),
            dict(both=0, swap=1, collapse=1, other=0),
        )

    def test_cluster_ratio(self):
        # Resample paired totals. Naive averaging of percentages gives 1/2.
        counts = [[9, 0, 9, 9, 0], [1, 1, 0, 0, 1]]
        d = summarize(counts, np.array([[0, 1], [1, 0]]))
        np.testing.assert_allclose(d["passiveInterval"], [0.9, 0.9])
        self.assertAlmostEqual(d["gain"], 0.8)
        self.assertEqual(d["uncertaintyCheck"], "sparse")
        with self.assertRaises(ValueError):
            summarize([[2, 0, 1, 0, 0]], np.array([[0]]))

    def test_repeated_receipts(self):
        z = np.array([[0, 0], [1, 0]])
        paid = np.array([0, 0, 0, 1])
        self.assertEqual(compare(paid, z)[2], 3)
        self.assertEqual(compare(np.unique(paid), z)[2], 1)

    def test_original_from_ledger(self):
        old = OUT.parent / "survival"
        paid = load(old / "paid.json")
        back = load(old / "back.json")
        for name in READERS:
            hit = []
            unique = {}
            for ix, a in paid.items():
                z = back[ix]["readers"][name]
                for _, t, r in a["logs"]["fixed"][:48]:
                    if r == "yes":
                        unique[ix, t] = z[2 * t + 1] == t
                hit.extend(
                    z[2 * t + 1] == t
                    for _, t, r in a["logs"]["fixed"][:48]
                    if r == "yes"
                )
            self.assertEqual((sum(hit), len(hit)), (401, 402))
            self.assertEqual((sum(unique.values()), len(unique)), (150, 151))

    def test_replication_from_counts(self):
        from collections import Counter

        paid = load(OUT / "paid.json")["blocks"]
        back = load(OUT / "back.json")["blocks"]
        result = load(OUT / "results.json")
        counts = Counter(
            (i, t) for i, a in paid.items() for _, t, r in a["paid"] if r == "yes"
        )
        eligible = {
            (str(i), t)
            for i in range(N)
            for t in range(24)
            if block(i)[3][t // 2] == "single"
        }
        self.assertTrue(counts.keys() <= eligible)
        errors = []
        for reader in READERS:
            missed = {
                (i, t)
                for i, t in eligible
                if back[i]["returns"][reader][2 * t + 1] != t
            }
            errors.append(missed & counts.keys())
            actual = result["results"]["returns"][reader]
            self.assertEqual(
                actual["paid"]["passive"],
                sum(n for key, n in counts.items() if key not in missed),
            )
            self.assertEqual(actual["unique"]["passive"], len(counts.keys() - missed))
            self.assertEqual(actual["balanced"]["passive"], len(eligible - missed))
            self.assertEqual(actual["balanced"]["n"] - actual["unique"]["n"], 60)
        self.assertEqual(errors[0], errors[1])
        self.assertEqual(len(errors[0]), 7)


@unittest.skipUnless(os.environ.get("Q46_INPUTS"), "optional prior Q46 input archive")
class TestOldInputs(unittest.TestCase):
    def test_frozen_reader(self):
        w = Path(os.environ["Q46_INPUTS"])
        m = historical(w / "group")
        paid = load(OUT.parent / "survival/paid.json")
        back = load(OUT.parent / "survival/back.json")
        for ix, old in paid.items():
            p = w / ix
            self.assertEqual(
                [list(e) for e in schedule(m, p)["paid"]], old["logs"]["fixed"][:48]
            )
            _, k, ids = keys_for(p)
            scores = checked_scores(m, archive(p, "returns", old["texts"]), k)
            for name in READERS:
                self.assertEqual(
                    ids[scores[name].argmax(1)].tolist(), back[ix]["readers"][name]
                )


if __name__ == "__main__":
    unittest.main()
