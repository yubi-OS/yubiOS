"""Verification limits and budget accounting for multi-source Q60 discovery."""

import json
import unittest
from copy import deepcopy
from unittest.mock import Mock

from q59d_fixture import digest, dumps
from q60d_evaluate import example
from q60d_fixture import ROOT, SCENES, freeze, make
from q60d_reader import Journal, acquire, discover, replay, verify_proof


class Discovery(unittest.TestCase):
    def test_recipe_and_cli_fixture(self):
        d = json.loads((ROOT / "design.json").read_text())
        self.assertEqual(dumps(d), dumps(freeze()))
        self.assertEqual(d["distinct_queries"], 192)
        self.assertEqual(
            example(), json.loads((ROOT / "example-receipt.json").read_text())
        )

    def test_no_unpaid_access(self):
        trials, _ = make(2, 2)
        for scene in SCENES:
            for budget in (0, 1, 2, 8, 9, 17, 18, 19, 20, 39, 40, 51, 122):
                s = Mock(wraps=Journal(*trials[scene]))
                ans = acquire(s, budget=budget)
                costs = ans["charges"]
                self.assertLessEqual(ans["cost"], budget)
                self.assertEqual(sum(costs.values()), ans["cost"])
                self.assertEqual(costs["directory"], s.directory.call_count * 2)
                self.assertEqual(costs["titles"], s.title.call_count)
                self.assertEqual(costs["attempt"], s.fetch.call_count * 7)
                self.assertEqual(costs["verification"], s.verified.call_count * 3)
                self.assertEqual(
                    costs["archive_lookup"],
                    sum(c.args[1] == "archive" for c in s.fetch.call_args_list) * 2,
                )
                self.assertEqual(
                    [c.args for c in s.fetch.call_args_list],
                    [(e["address"], e["source"]) for e in ans["trace"]],
                )
                if scene == "untrusted":
                    self.assertEqual((s.title.call_count, s.fetch.call_count), (0, 0))

    def test_scope_and_count(self):
        search, archive, reg = make(3, 0)[0]["intact"]
        for value in (
            None,
            {},
            dict(reg, query="bad"),
            dict(reg, reports=True),
            dict(reg, receipts={"x": "no"}),
        ):
            self.assertIsNone(discover(search, archive, value)["joint"])
        with self.assertRaises(ValueError):
            discover(search, archive, reg, policy="self59")

    def test_incomplete_is_not_negative(self):
        for j, expected in (
            (0, "supported"),
            (1, "unknown"),
            (2, "defer"),
            (3, "defer"),
            (7, "defer"),
        ):
            trials, _ = make(2, j)
            for scenario in ("incomplete_register", "archive_down"):
                a = discover(*trials[scenario])
                self.assertEqual(a["prediction"], expected)
                self.assertEqual(a["joint"] is None, expected == "defer")
        conflict = discover(*make(2, 3)[0]["intact"])
        self.assertEqual(conflict["prediction"], "inconsistent")
        self.assertEqual(conflict["joint"], [])

    def test_missing_and_altered_rule(self):
        trial = make(2, 2)[0]
        for scene, cost in (("miss_rule", 40), ("forged_rule", 51)):
            docs = trial[scene]
            ans = discover(*docs)
            self.assertEqual(ans["cost"], cost)
            self.assertTrue(replay(*docs, ans))
            self.assertEqual(ans["prediction"], "unknown")
            self.assertTrue(any(c["source"] == "archive" for c in ans["proof"]))
            self.assertIsNone(discover(*docs, policy="subset")["joint"])
            self.assertIsNone(discover(*docs, budget=cost - 1)["joint"])
        down = discover(*trial["archive_down"])
        self.assertEqual(down["cost"], 77)
        self.assertEqual(down["charges"]["verification"], 18)

    def test_replay_is_stricter_than_joint_validity(self):
        docs = make(2, 0)[0]["reversed_report"]
        a = discover(*docs)
        self.assertTrue(replay(*docs, a))
        altered = dict(a, cost=0)
        self.assertTrue(verify_proof(*docs, altered))
        self.assertFalse(replay(*docs, altered))
        self.assertFalse(verify_proof(*docs, dict(a, proof=a["proof"][:-1])))
        self.assertFalse(verify_proof(*docs, dict(a, joint=[])))
        self.assertFalse(verify_proof(*docs, dict(a, proof=a["proof"] + a["proof"])))
        search, archive, register = deepcopy(docs)
        addr = next(c["address"] for c in a["proof"] if c["source"] == "archive")
        archive[addr] = search["records"][addr]["body"]
        self.assertFalse(verify_proof(search, archive, register, a))
        self.assertIsNone(discover(search, archive, register)["joint"])

    def test_refuse_unsupported_registered_premise(self):
        docs = make(2, 0)[0]["intact"]
        search, _, registry = docs
        a = discover(*docs)
        addr = a["proof"][0]["address"]
        body = search["records"][addr]["body"]
        body["text"] = "If " + body["text"]
        registry["receipts"][addr] = digest(dumps(body))
        result = discover(*docs)
        self.assertEqual(result["reason"], "unsupported registered body")
        self.assertIsNone(result["joint"])

    def test_unapproved_hit_ignored(self):
        trial = make(2, 0)[0]
        self.assertEqual(discover(*trial["extra_hit"]), discover(*trial["intact"]))

    def test_bad_register_can_overturn_a_supported_world(self):
        view, archive, reg = make(2, 2)[0]["forged_rule"]
        self.assertEqual(discover(view, archive, reg)["prediction"], "unknown")
        bad = discover(view, archive, view["manifest"])
        self.assertIn(bad["prediction"], ("contradicted", "inconsistent"))
        self.assertFalse(verify_proof(view, archive, reg, bad))
