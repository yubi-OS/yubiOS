"""Checks for event identification, scope loss and unresolved cases."""

import json
import unittest

from q57_links import evaluate


def row(event, family="repeat", text="Aria sent June 3 maps.", reverse=False):
    fields = {
        "actor": "June" if reverse else "Aria",
        "recipient": "Aria" if reverse else "June",
        "verb": "send",
        "negative": False,
        "count": 3,
        "item": "maps",
    }
    return {
        "gold": fields,
        "output": fields,
        "caption": "Aria sent June three maps.",
        "family": family,
        "scenario": family,
        "text": text,
        "time": "Monday",
        "event": event,
    }


def pred(labels, edges=(), bought=()):
    return {"labels": labels, "edges": edges, "bought": bought, "cut": 0.5}


class LinkAudit(unittest.TestCase):
    def test_occurrences_merged_and_split(self):
        pool = [row(0), row(0), row(1), row(2)]
        result = evaluate([pool], [pred([0, 1, 1, 2], [(0, 1, 0.8), (1, 2, 0.6)])])
        stats = result["identifiable"]
        self.assertEqual((stats["split_events"], stats["merged_clusters"]), (1, 1))
        self.assertEqual(stats["events"], 3)
        self.assertEqual(stats["exact"], 1)
        self.assertEqual(stats["link_precision"], 0)
        self.assertEqual(stats["link_recall"], 0)
        self.assertEqual(stats["no_match_recall"], 0.5)
        self.assertAlmostEqual(stats["retrieved_brier"], 0.2)
        self.assertEqual(stats["threshold_disagrees_with_partition"], 1)

    def test_excluded_claims_and_contaminated_clusters(self):
        pool = [
            row(0),
            row(0),
            row(1, "dispute"),
            row(1, "dispute", reverse=True),
            row(2, "hidden"),
            row(2, "hidden"),
        ]
        pool[3]["output"] = pool[2]["output"]
        result = evaluate(
            [pool], [pred([0, 0, 0, 0, 1, 2], [(0, 1, 1), (2, 3, 0), (4, 5, 0)])]
        )
        stats = result["identifiable"]
        self.assertEqual(stats["reports"], 2)
        self.assertEqual(stats["exact"], 1)
        self.assertEqual(stats["exact_without_unresolved"], 0)
        self.assertEqual(stats["retrieved_brier"], 0.0)
        self.assertEqual(result["unresolved"]["dispute"]["rendered_same_direction"], 1)
        self.assertEqual(result["unresolved"]["hidden"]["joined"], 0)
        self.assertLess(len(json.dumps(result, allow_nan=False)), 5000)

    def test_side_record_and_parity(self):
        pool = [row(0), {**row(1, text="Three maps went to June."), "time": "Tuesday"}]
        for bought, left in (([], 1), ([0], 1), ([0, 1], 0)):
            result = evaluate([pool], [pred([0, 1], bought=bought)])
            d = result["distinct_same_six_fields"]
            self.assertEqual(d["new_collision"], 1)
            self.assertEqual(d["caption_collision_rate"], 1)
            self.assertEqual(d["caption_collision_after_purchase"], left)
            self.assertEqual(d["caption_collision_full_time"], 0)
        pool[1] = row(1, text="June sent Aria 3 maps.", reverse=True)
        result = evaluate([pool], [pred([0, 1])])
        self.assertEqual(result["two_position_parity"]["correct"], 1)
        self.assertIsNone(result["distinct_same_six_fields"]["caption_collision_rate"])

    def test_aggregation_is_pool_local(self):
        a, b = [row(0), row(0)], [row(0), row(1)]
        result = evaluate([a, b], [pred([0, 0]), pred([0, 1])])
        self.assertEqual(result["identifiable"]["exact"], 3)
        self.assertEqual(result["pool_95"]["exact_recall"], [1.0, 1.0])
        self.assertIsNone(result["identifiable"]["retrieved_brier"])

    def test_invalid_edge(self):
        with self.assertRaises(ValueError):
            evaluate([[row(0), row(0)]], [pred([0, 0], [(0, 1, 0.3), (1, 0, 0.7)])])


if __name__ == "__main__":
    unittest.main()
