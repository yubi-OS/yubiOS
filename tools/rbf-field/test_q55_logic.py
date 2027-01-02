"""Independent finite-model checks of the Q55 ledger semantics."""

import itertools
import json
import unittest

from q55_logic import solve


def atom(n, neg=False, **updates):
    return {
        "actor": "Ada",
        "recipient": "Ben",
        "verb": "send",
        "count": n,
        "item": "maps",
        "negative": neg,
        **updates,
    }


def key(a):
    return a["actor"], a["recipient"], a["verb"], a["item"]


def holds(world, a):
    return (world[key(a)] == a["count"]) != a["negative"]


class LedgerTests(unittest.TestCase):
    def test_exhaustive_two_direction_ledgers(self):
        # Literals 0,1,2 partition the unbounded domain into four equivalence
        # classes. Count 3 represents every larger value in the enumeration.
        pool = [
            atom(n, neg, actor=a, recipient=b)
            for a, b in (("Ada", "Ben"), ("Ben", "Ada"))
            for n in range(3)
            for neg in (False, True)
        ]
        keys = sorted({key(row) for row in pool})
        worlds = [
            dict(zip(keys, values, strict=True))
            for values in itertools.product(range(4), repeat=2)
        ]
        verdicts = {
            frozenset(): "inconsistent",
            frozenset({True}): "supported",
            frozenset({False}): "contradicted",
            frozenset({True, False}): "unknown",
        }
        checks = 0
        for size in range(4):
            for facts in itertools.combinations_with_replacement(pool, size):
                feasible = [w for w in worlds if all(holds(w, a) for a in facts)]
                for claim in pool:
                    result = solve(list(facts), claim)
                    possible = frozenset(holds(w, claim) for w in feasible)
                    self.assertEqual(result["prediction"], verdicts[possible])
                    self.assertEqual(
                        set(result["witnesses"]), {str(b).lower() for b in possible}
                    )
                    rows = result["trace"]["ledger"]
                    self.assertEqual(
                        sorted(i for row in rows for i in row["indices"]),
                        list(range(size)),
                    )
                    if not feasible:
                        self.assertTrue(any(row["example"] is None for row in rows))
                    for truth, value in result["witnesses"].items():
                        world = {tuple(r["key"]): r["example"] for r in rows}
                        world[key(claim)] = value
                        self.assertTrue(all(n >= 0 for n in world.values()))
                        self.assertTrue(all(holds(world, a) for a in facts))
                        self.assertEqual(holds(world, claim), truth == "true")
                    checks += 1
        self.assertEqual(checks, 5460)

    def test_fields_are_independent_and_exclusions_are_local(self):
        for change in (
            {"actor": "Cai"},
            {"recipient": "Cai"},
            {"actor": "Ben", "recipient": "Ada"},
            {"verb": "sell"},
            {"item": "tickets"},
        ):
            result = solve([atom(3), atom(7, True)], atom(3, **change))
            self.assertEqual(result["prediction"], "unknown")
            result = solve([atom(3), atom(3, True)], atom(3, **change))
            self.assertEqual(result["prediction"], "inconsistent")

    def test_finite_exclusions_leave_a_witness(self):
        exclusions = [atom(i, True) for i in range(200)]
        result = solve(exclusions, atom(200, True))
        self.assertEqual(result["witnesses"], {"false": 200, "true": 201})
        huge = 10**27
        self.assertEqual(
            solve([atom(huge)], atom(huge, True))["witnesses"], {"false": huge}
        )
        self.assertEqual(solve([], atom(0))["witnesses"], {"true": 0, "false": 1})

    def test_metadata_and_duplicate_facts(self):
        baseline = solve([atom(3), atom(3)], atom(4, True))
        result = solve(
            [atom(3, label="contradicted"), atom(3, source=object())],
            atom(4, True, prediction="unknown"),
        )
        self.assertEqual(result, baseline)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertEqual(result["witnesses"], {"true": 3})

    def test_invalid_frames_do_not_become_unknown(self):
        for frame in (
            atom(-1),
            atom(True),
            atom(2.0),
            atom(1, 1),
            atom(3, actor="Ben"),
            atom(2, verb=" "),
            atom(3, item=None),
            {},
        ):
            with self.assertRaises(ValueError):
                solve([frame], atom(0))
            with self.assertRaises(ValueError):
                solve([], frame)
        with self.assertRaises(TypeError):
            solve([None], atom(0))
        with self.assertRaises(TypeError):
            solve([], None)
        with self.assertRaises(TypeError):
            solve({}, atom(0))


if __name__ == "__main__":
    unittest.main()
