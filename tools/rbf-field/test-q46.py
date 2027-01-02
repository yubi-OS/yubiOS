"""Q46 unit controls, plus vector checks when given the fit archive."""

import os, unittest, tempfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
from q46_data import VOCAB, write, manifests
from q46_model import (
    fit_direction,
    receiver,
    proposal,
    bank,
    purchase,
    load,
    OUT,
    historical,
    restore,
    forecast,
    matrix,
)
from q46_freeze import bind
from q46_audit import interval, classify
from q45_policy import acquire
from q45_freeze import answer


class Public(unittest.TestCase):
    def test_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(Path(tmp), 0, len(VOCAB))
        for i in range(len(VOCAB)):
            texts, b, g, s = manifests(i)
            self.assertEqual(len(g), 96)
            self.assertEqual(len(b["visible"]), 10)
            for j, a in enumerate(g):
                t = a["target"]
                self.assertEqual(
                    answer(s[j], b["events"][t]),
                    dict(
                        single="yes",
                        missing="yes",
                        conflict="conflict",
                        unknown="unknown",
                    )[a["state"]],
                )
                self.assertEqual(t // 2 in b["visible"], a["state"] != "missing")
                self.assertEqual(g[j ^ 2]["target"], t ^ 1)
                self.assertEqual(g[j ^ 1]["voice"], a["voice"] ^ 1)

    def test_pair_types(self):
        c = classify(np.arange(8), [0, 1, 3, 2, 5, 5, 2, 3])
        self.assertEqual([c[k] for k in ("both", "swap", "collapse", "other")], [1] * 4)

    def test_paired_blocks(self):
        a = np.array([[1, 1], [0, 0]], bool)
        r = interval(a, ~a)
        self.assertEqual(r["gain"], 0)
        np.testing.assert_array_equal(r["interval"], [-1, 1])

    def test_odd(self):
        w = fit_direction([np.array([[0.1, 1], [0.2, 2]])])
        self.assertEqual(w[0], 0)
        self.assertGreater(w[1], 0)

    def test_terminal(self):
        plan = np.array([[0, 1], [2, 3], [4, 5], [6, 7]])
        for cap in range(7):
            calls = acquire(
                plan,
                np.ones_like(plan),
                lambda i, t: ["no", "yes", "unknown", "conflict"][i],
                cap,
            )
            self.assertEqual(len(calls), min(cap, 5))
            self.assertTrue(all(i == 0 for i, t, r in calls if t % 2))


@unittest.skipUnless(
    os.environ.get("Q46_INPUTS"), "set Q46_INPUTS for fit-vector controls"
)
class Vector(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(os.environ["Q46_INPUTS"])
        cls.w = root / "0"
        cls.model = historical(root / "group")
        cls.k, cls.ids = bank(cls.w)
        cls.policy = restore(load(OUT / "lock.json")["policy"])

    def test_boundary(self):
        calls = []

        def observe(w, name):
            calls.append(name)
            return matrix(w, name)

        with patch("q46_model.matrix", side_effect=observe):
            p = proposal(self.model, self.w, self.policy)
        self.assertEqual(calls, ["keys", "queries"])
        logs, sent = purchase(self.w, p)
        ledger = bind(self.w, p, logs, sent)
        self.assertTrue(ledger["sent"])
        row = next(iter(sent))
        sent[row][2] = 8193
        with self.assertRaises(ValueError):
            bind(self.w, p, logs, sent)

    def test_permutation(self):
        def features(k):
            return forecast(self.model, k, self.policy)[0].reshape(-1, 2, 2, 4)

        np.testing.assert_allclose(
            features(self.k)[::-1], features(self.k[::-1]), atol=1e-10
        )
        np.testing.assert_allclose(
            features(self.k)[:, ::-1], features(self.k[:, [2, 3, 0, 1]]), atol=1e-10
        )

    def test_single_message(self):
        x = matrix(self.w, "returns")

        def read(a):
            return receiver(
                self.model, a, self.k, self.policy["coef"], self.policy["scale"]
            )[0]

        bulk = read(x)
        for i in [0, 4, 19, 31]:
            row = read(x[i : i + 1])
            for k in row:
                self.assertEqual(row[k][0], bulk[k][i])


if __name__ == "__main__":
    unittest.main()
