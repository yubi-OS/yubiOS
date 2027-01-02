import unittest
from itertools import combinations, product

import numpy as np
from coverage_audit import chance, diagnostic, panel
from coverage_data import PAIRS, N, block
from coverage_freeze import balanced


class Coverage(unittest.TestCase):
    def test_permuted_slots_and_text(self):
        for i in range(N):
            texts, events, states, slots, y = block(i)
            self.assertEqual(len(set(slots)), 10)
            self.assertTrue(np.all((slots[::2] ^ 1) == slots[1::2]))
            self.assertEqual(sum(states[s // 2] == "yes" for s in slots), 6)
            self.assertEqual(np.bincount(y[:96]).tolist(), [8] * 12)
            for j, s in enumerate(slots):
                a, v, b = events[s]
                self.assertEqual(texts[200 + j], f"Report — {b} was {v} by {a}.")
                self.assertEqual(texts[20 * (j // 2) + 2 * (j % 2)], f"{a} {PAIRS[i][1]} {b}")
            for j, t in enumerate(y[:96]):
                a, v, b = events[t]
                q = texts[100 + j]
                p = texts[210 + j]
                who = "former" if q.index(a) < q.index(b) else "latter"
                other = "latter" if who == "former" else "former"
                self.assertEqual(q.replace("the " + who, a).replace("the " + other, b), p)
                self.assertTrue(p.endswith((f"{a} {v} {b}.", f"{b} was {v} by {a}.")))

    def test_exact_nulls(self):
        for m in range(1, 7):
            for n in range(m + 1):
                for k in range(m + 1):
                    c, t, s, u = chance(n, m, k)
                    hits = [sum(x[:n]) for x in product([0, 1], repeat=m)]
                    fixed = [sum(i < n for i in row) for row in combinations(range(m), k)]
                    np.testing.assert_allclose(
                        [c, t, s, u],
                        [
                            np.mean(np.array(hits) > 0),
                            np.mean(hits),
                            np.mean(np.array(fixed) > 0),
                            np.mean(fixed),
                        ],
                    )

    def test_repeats_and_swaps(self):
        y = np.repeat(np.arange(10), 8)
        ok = np.arange(10) < 6
        z = diagnostic(y, y, np.arange(80), ok, ok)
        self.assertEqual((z["distinct"], z["total"], z["repeat"], z["both"]), (6, 48, 42, 3))
        wrong = diagnostic(y, y ^ 1, np.arange(80), ok, ok)
        self.assertEqual((wrong["distinct"], wrong["misassigned"]), (0, 6))
        z = diagnostic(y, y, np.arange(80), ok, np.arange(10) != 3)
        self.assertEqual((z["distinct"], z["unreadable"]), (5, 1))

    def test_budget_without_replacement(self):
        order = np.array([3, 2, 1, 0, 4, 5])
        slots = np.array([2, 1, 0, 0, 1, 0])
        self.assertEqual(balanced(order, slots).tolist(), [3, 1, 0, 2, 4, 5])

    def test_simulated_receipts(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from q48_data import save

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            save(root / "0.json", block(0)[0])
            rng = np.random.default_rng(99001)
            rng.normal(size=(306, 1024)).astype("<f4").tofile(root / "0.f32")
            from coverage_audit import ARMS

            entry = {"receiver": list(range(10))}
            d = {"slots": {}, "order": {}}
            for order, key in ARMS.values():
                d["slots"][key] = rng.integers(10, size=100)
                d["order"][order] = rng.permutation(100)
            entry["former"] = d
            a, logs = panel(root, 0, entry, "former")
            self.assertEqual(a["ceiling"], 6)
            for name, log in logs.items():
                self.assertEqual(len(log), 50)
                self.assertEqual(
                    len({row[1] for row in log if row[-1]}), a["policies"][name]["distinct"]
                )

    def test_thinning(self):
        from coverage_audit import thinning

        c = np.array([0, 1, 2, 3, 4, 5, 6, 7, 8])
        out = thinning(c)
        self.assertEqual(out["retain1"], sum(c) / 8)
        self.assertEqual(out["retain8"], 8)
        for r in (2, 4, 6):
            exact = np.mean(
                [
                    sum(any(i < h for i in indices) for h in c)
                    for indices in combinations(range(8), r)
                ]
            )
            self.assertAlmostEqual(exact, out[f"retain{r}"])

    def test_reduced_pool_order(self):
        from coverage_sparse import order_pool

        rng = np.random.default_rng(8700)
        order = rng.permutation(100)
        rank = np.argsort(order)
        slots = rng.integers(10, size=100)
        pools = np.array([rng.permutation(100)[:28] for _ in range(16)])
        for diversify in (True, False):
            selected = order_pool(pools, rank, slots, diversify)
            for pool, out in zip(pools, selected, strict=True):
                expected = np.array([j for j in order if j in pool])
                if diversify:
                    expected = balanced(expected, slots)
                np.testing.assert_array_equal(out, expected[:14])

    def test_reach_transitions(self):
        from coverage_reach import transitions

        z = transitions([([0, 0, 2, 3], [0, 1, 1, 4])])
        self.assertEqual(z["table"], [[0, 1, 0], [0, 0, 1], [1, 0, 0]])
        self.assertEqual(z["comparison"], {"reached": 2, "both": 1, "distinct": 3})
