"""The scorer must distinguish preservation of an error from a repair."""

import unittest

import numpy as np
from q54_judgments import components, judgment_stats, paired, reconstruction


class JudgmentTests(unittest.TestCase):
    def test_component_chain_and_reversal(self):
        g = components(
            [("p", "h", 0), ("z", "b", 1), ("x", "h", 1), ("b", "z", 0), ("p", "x", 2)]
        )
        self.assertEqual(len(set(g)), 2)
        self.assertEqual(g[0], g[2])
        self.assertEqual(g[2], g[4])
        self.assertEqual(g[1], g[3])

    def test_preserving_errors_is_distinct_from_correcting_them(self):
        pred = np.array([[0, 2, 2], [1, 1, 2], [0, 2, 2], [0, 1, 1]])
        stats = judgment_stats(pred, np.array([0, 1, 2]), np.arange(3))
        self.assertEqual(stats["source"]["agreement"], 3)
        self.assertEqual(stats["source"]["gold"], 2)
        self.assertEqual(stats["feedback"]["original_wrong_repaired"], 1)
        self.assertEqual(stats["feedback"]["original_right_lost"], 1)
        self.assertEqual(stats["feedback"]["agreement"], 1)
        self.assertEqual(stats["feedback"]["gold"], 2)
        self.assertEqual(stats["feedback_vs_greedy"]["gold"]["rescues"], 1)
        self.assertEqual(stats["feedback_vs_greedy"]["gold"]["losses"], 1)
        self.assertEqual(stats["feedback_vs_greedy"]["agreement"]["gain"], 0.0)

    def test_block_resampling_and_zero_difference(self):
        groups = np.array([0, 1, 1, 1])
        self.assertEqual(paired(np.zeros(4), groups)["ci"], [0.0, 0.0])
        out = paired(np.array([1, 0, 0, 0]), groups)
        self.assertEqual(out["gain"], 0.25)
        self.assertEqual(out["ci"], [0.0, 1.0])

    def test_cosine_and_token_order(self):
        x = np.ones(1024)
        a, b = "No birds sing", "Birds sing"
        out = reconstruction([a], [b], {a: x}, {b: x})
        self.assertEqual(out["above_90_inexact"], 1)
        self.assertEqual(out["cue_drops"], 1)
        self.assertEqual(out["exact"], 0)
        self.assertEqual(out["token_f1"], 0.8)
