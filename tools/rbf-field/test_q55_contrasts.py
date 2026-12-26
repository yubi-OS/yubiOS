"""Analytic Q55 controls. No embeddings, checkpoints or evaluation files."""

import json
import unittest

from q55_contrasts import summarize
from q55_frames import challenge, fact


class FactorTests(unittest.TestCase):
    def setUp(self):
        self.rows = challenge()
        self.decoded = [fact(r) for r in self.rows]

    def test_exact_and_reordered(self):
        result = summarize(self.rows, self.decoded)
        self.assertEqual(result, summarize(self.rows[::-1], self.rows[::-1]))
        self.assertEqual(result, json.loads(json.dumps(result)))
        self.assertEqual(result["exact"], 256)
        for edge in result["edges"].values():
            self.assertEqual((edge["n"], edge["both_exact"]), (128, 128))
        j = result["judgments"]
        self.assertEqual(j["correct_with_both_frames_exact"], 768)
        self.assertEqual(j["complete_triplets"], 256)
        self.assertEqual(j["conflict_and_unknown"], 256)
        counts = result["count_and_voice_control"]
        self.assertEqual(counts["correct"], 256)
        for label in ("contradicted", "unknown"):
            self.assertEqual(counts["confusion"][label][label], 128)

    def test_one_missing_preserves_full_denominators(self):
        self.decoded[0] = None
        result = summarize(self.rows, self.decoded)
        self.assertEqual((result["decoded"], result["n"]), (255, 256))
        for edge in result["edges"].values():
            self.assertEqual((edge["one_exact"], edge["both_exact"]), (1, 127))
        # One premise affects its own three claims plus three distinct reverse
        # queries where it is the claim. Four anchors lose a complete triplet.
        j = result["judgments"]
        self.assertEqual((j["n"], j["correct"], j["unavailable"]), (768, 762, 6))
        self.assertEqual(j["complete_triplets"], 252)
        self.assertEqual(j["conflict_and_unknown"], 253)
        self.assertEqual(j["confusion"]["unknown"]["unavailable"], 2)
        self.assertEqual(result["count_and_voice_control"]["correct"], 254)

    def test_unavailable_never_counts_as_unknown(self):
        result = summarize(self.rows, [None] * 256)
        j = result["judgments"]
        self.assertEqual(j["by_label"]["unknown"], 0)
        self.assertEqual(j["correct"], 0)
        self.assertEqual(j["unavailable"], 768)
        self.assertEqual(result["count_and_voice_control"]["correct"], 0)
        self.assertTrue(
            all(e["neither_exact"] == 128 for e in result["edges"].values())
        )

    def test_systematic_role_swap_preserves_all_relational_labels(self):
        for r in self.decoded:
            r["actor"], r["recipient"] = r["recipient"], r["actor"]
        result = summarize(self.rows, self.decoded)
        self.assertEqual(result["exact"], 0)
        self.assertEqual(result["judgments"]["correct_with_frame_error"], 768)
        self.assertEqual(result["judgments"]["complete_triplets"], 256)

    def test_negation_erasure(self):
        for r in self.decoded:
            r["negative"] = False
        result = summarize(self.rows, self.decoded)
        self.assertEqual(result["edges"]["negation"]["one_exact"], 128)
        for name in ("role", "voice", "count"):
            self.assertEqual(result["edges"][name]["both_exact"], 64)
        j = result["judgments"]
        self.assertEqual(j["confusion"]["contradicted"]["supported"], 256)
        self.assertEqual(j["correct"], 512)
        self.assertEqual(j["complete_triplets"], 0)
        self.assertEqual(j["conflict_and_unknown"], 0)

    def test_destroying_counts_can_escape_main_judgments(self):
        for r in self.decoded:
            r["count"] = 42
        result = summarize(self.rows, self.decoded)
        self.assertEqual(result["edges"]["count"]["neither_exact"], 128)
        self.assertEqual(result["judgments"]["correct"], 768)
        self.assertEqual(result["count_and_voice_control"]["correct"], 0)

    def test_validate_pairing(self):
        with self.assertRaises(ValueError):
            summarize(self.rows, self.decoded[1:])
        with self.assertRaises(ValueError):
            summarize(self.rows[1:], self.decoded[1:])
        with self.assertRaises(ValueError):
            summarize([self.rows[1], *self.rows[1:]], self.decoded)
        self.rows[7]["negative"] = False
        with self.assertRaises(ValueError):
            summarize(self.rows, self.decoded)
