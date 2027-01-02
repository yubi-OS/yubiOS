"""Independent finite-world checks of the scoped orientation mutex."""

import itertools
import unittest

from q56v_ledger import atom, predict, report


class MutexLedgerTests(unittest.TestCase):
    def test_hand_labels(self):
        r = report()
        self.assertEqual(r["n"], 22)
        self.assertEqual(r["scores"]["scoped"]["correct"], 22)
        self.assertEqual(r["scores"]["independent"]["correct"], 16)
        self.assertEqual(r["scores"]["q55"]["correct"], 14)
        self.assertEqual(
            r["scores"]["global"]["errors"],
            {"supported to inconsistent": 3, "unknown to contradicted": 3},
        )

    def test_finite_worlds(self):
        # Equality literals 0 and 3 plus the positivity constraint partition
        # the unbounded count domain into 0, 3 and all remaining positives.
        keys = list(itertools.product(("E1", "log"), ("AB", "BA")))
        pool = [
            atom(scope, direction, n, denied)
            for scope, direction in keys
            for n in (0, 3)
            for denied in (False, True)
        ]
        worlds = list(itertools.product((0, 1, 3), repeat=4))

        def holds(world, f):
            i = keys.index((f["scope"], f["actor"] + f["recipient"]))
            return (world[i] == f["count"]) != f["negative"]

        tables = {
            "independent": worlds,
            "scoped": [w for w in worlds if w[0] * w[1] == 0],
            "global": [w for w in worlds if (w[0] + w[2]) * (w[1] + w[3]) == 0],
        }
        labels = {
            frozenset(): "inconsistent",
            frozenset([True]): "supported",
            frozenset([False]): "contradicted",
            frozenset([False, True]): "unknown",
        }
        checked = 0
        for policy, table in tables.items():
            for size in range(3):
                for facts in itertools.combinations_with_replacement(pool, size):
                    possible = [w for w in table if all(holds(w, f) for f in facts)]
                    for claim in pool:
                        expected = labels[frozenset(holds(w, claim) for w in possible)]
                        result = predict(list(facts), claim, {"E1"}, policy)
                        self.assertEqual(result, expected, (policy, facts, claim))
                        checked += 1
        self.assertEqual(checked, 7344)

    def test_scope_integrity(self):
        direct, reverse = atom("doc", "AB"), atom("doc", "BA")
        # Misidentifying a multi-event context as unique can create an error.
        self.assertEqual(predict([direct], reverse, set(), "scoped"), "unknown")
        self.assertEqual(predict([direct], reverse, {"doc"}, "scoped"), "contradicted")
        self.assertEqual(
            predict([atom(None, "AB")], atom(None, "BA"), {None}, "scoped"), "unknown"
        )
        for update in ({"item": "books"}, {"verb": "mail"}, {"actor": "C"}):
            claim = {**reverse, **update}
            self.assertEqual(predict([direct], claim, {"doc"}, "scoped"), "unknown")
        with self.assertRaises(ValueError):
            predict([direct], reverse, set(), "invalid")
