"""Q59 discovery. Test the paid interface as well as the complete solver."""

import json
import unittest
from copy import deepcopy
from unittest.mock import Mock

from q59_joint import reference
from q59d_fixture import ROOT, digest, dumps, make
from q59d_reader import (
    Store,
    acquire,
    complete,
    discover,
    lookup,
    parse_card,
    parse_query,
    replay,
    verify_proof,
)


class TestDiscovery(unittest.TestCase):
    def setUp(self):
        self.bundle, self.key = make(3, 0)
        self.answer = json.loads((ROOT / "example-receipt.json").read_text())
        self.first = self.answer["trace"][0]["address"]

    def test_costed_store(self):
        store = Mock(wraps=Store(self.bundle))
        a = acquire(store)
        self.assertEqual(a, self.answer)
        self.assertEqual(store.inventory.call_count, 1)
        self.assertEqual(store.title.call_count, 8)
        self.assertEqual(
            [c.args[0] for c in store.fetch.call_args_list],
            [x["address"] for x in a["trace"]],
        )
        self.assertEqual(store.verify.call_count, 5)
        self.assertEqual(a["cost"], 2 + 8 + 5 * (7 + 3))
        self.assertTrue(verify_proof(self.bundle, a))
        self.assertTrue(replay(self.bundle, a))

    def test_no_unpaid_bodies(self):
        # The unrequested South notice can change without affecting acquisition.
        south = next(p for p, k in self.key["topics"].items() if k == 2)
        body = self.bundle["records"][south]["body"]
        body["text"] = body["text"].replace("were planned", "occurred")
        self.bundle["manifest"]["receipts"][south] = digest(dumps(body))
        self.assertEqual(discover(self.bundle), self.answer)
        self.bundle["records"][south].pop("body")
        self.assertEqual(discover(self.bundle), self.answer)

    def test_proof_only_and_full_replay(self):
        a = deepcopy(self.answer)
        a["proof"].pop()
        self.assertFalse(verify_proof(self.bundle, a))
        a = deepcopy(self.answer)
        a["citations"][0]["range"][1] -= 1
        self.assertFalse(verify_proof(self.bundle, a))
        self.assertFalse(replay(self.bundle, a))
        a = deepcopy(self.answer)
        a["cost"] -= 1
        self.assertTrue(verify_proof(self.bundle, a))
        self.assertFalse(replay(self.bundle, a))

    def test_budget_and_no_title_control(self):
        for b in range(60):
            a = discover(self.bundle, budget=b)
            self.assertIsNone(a["joint"])
            self.assertLessEqual(a["cost"], b)
        self.assertEqual(discover(self.bundle, budget=60)["prediction"], "unknown")
        fixed = discover(self.bundle, policy="fixed")
        ablated = discover(self.bundle, policy="value_no_titles")
        self.assertEqual(fixed, dict(ablated, policy="fixed"))
        with self.assertRaises(ValueError):
            discover(self.bundle, budget=True)

    def test_independent_inventory(self):
        for missing in (None, {}, {"reports": 3}):
            a = discover(dict(self.bundle, manifest=missing))
            self.assertEqual((a["prediction"], a["cost"]), ("defer", 2))
        self.bundle["records"].pop(self.first)
        self.assertEqual(discover(self.bundle)["reason"], "inventory mismatch")

    def test_forgery_absence_and_bad_scope(self):
        item = self.bundle["records"][self.first]
        item["body"]["text"] = item["body"]["text"].replace(
            "morning", "morning or afternoon"
        )
        forged = discover(self.bundle)
        self.assertEqual((forged["cost"], forged["reason"]), (20, "invalid receipt"))
        self.bundle["manifest"]["receipts"][self.first] = digest(dumps(item["body"]))
        self.assertEqual(discover(self.bundle)["reason"], "out-of-scope report")
        item.pop("body")
        missing = discover(self.bundle)
        self.assertEqual((missing["cost"], missing["reason"]), (17, "fetch failed"))

    def test_licensed_only_at_scheduled_date(self):
        north = next(p for p, k in self.key["topics"].items() if k == 1)
        planned = self.bundle["records"][north]["body"]["text"]
        actual = planned.replace("were planned", "occurred")
        for text, value in [
            (actual, 1),
            (planned, 0),
            ('"' + actual + '"', 0),
            (actual.replace("Wednesday", "Tuesday"), 0),
        ]:
            self.assertEqual(
                parse_card(
                    {"text": text, "serial": None}, parse_query(self.bundle["query"]), 3
                )[:2],
                (3, value),
            )

    def test_conflict_is_certified_reciprocal_is_possible(self):
        self.assertEqual(lookup((0, 1, None, 1, None))[0], ())
        self.assertEqual(lookup((0, 1, 0, None))[0], (("01", True),))
        self.assertIsNone(lookup((0, 1, None, None))[0])
        self.assertNotIn(("0123", False), complete((0,) * 4, (0, 0)))
        joint = complete((0, 3, 5), (0, 1))
        self.assertEqual(joint, reference((0, 3, 5), 0, 1)[2])
        self.assertNotIn(("012", False), joint)
        self.assertIn(("012", True), joint)

    def test_controlled_solver_agreement(self):
        for n in (2, 3, 4):
            for j in range(8):
                b, k = make(n, j)
                label, _, pairs = reference(
                    tuple(k["facts"]), *(m == "actual" for m in k["modes"])
                )
                a = discover(b)
                self.assertEqual(a["prediction"], label)
                self.assertEqual(a["joint"], [list(pair) for pair in pairs])
                self.assertTrue(verify_proof(b, a))
        self.assertAlmostEqual(lookup((None,) * 5, 3)[1], 4.2253086419753085)
