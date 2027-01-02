"""Small synthetic tests independent of the held-out embedding store."""

import unittest
import numpy as np
from q47_data import block, TOTAL, OPEN, N
from q47_freeze import parse
from q47_model import choose, margins, outcomes
from q45_freeze import answer
from q45_policy import acquire


class Cases(unittest.TestCase):
    def test_rules(self):
        x = np.array(
            [[0, 0.1, 0.1, 0], [0, 0.025, 0, 0], [0, 0.026, 0, 0], [0, 0, 0, 0.5]]
        )
        np.testing.assert_array_equal(choose(x, 0.025), [0, 0, 1, 3])

    def test_bias_and_swap(self):
        # Good, systematic reversal, persistent first label and tie.
        s = np.zeros((2, 2, 4, 2, 2))
        for j in range(2):
            s[j, :, :, j, 0] = [[2, -2, 2, 0], [-2, 2, 1, 0]]
            s[j, :, :, j, 1] = 0
            s[j, :, :, 1 - j, :] = -5
        s[0, 0, 0, 1, 0] = 4
        a = margins(s.reshape(-1, 4))
        np.testing.assert_array_equal(a[0, :, 2], [2, -2, -1, 0])
        self.assertLess(a[0, 0, 3], 0)
        pred = s.reshape(2, 2, 4, 4).argmax(3)
        y = outcomes(np.stack([pred, pred]), np.stack([a, a]))
        self.assertTrue(y[0, 0, 6] and y[1, 0, 0] and y[1, 1, 5] and y[1, 2, 4])

    def test_packets(self):
        for i in range(TOTAL):
            texts, b, src, state = block(i)
            self.assertEqual(len(set(texts["queries"])), 96)
            self.assertEqual(state.count("single"), 8)
            for j, ev in enumerate(b["events"]):
                for h, name in enumerate(("returns", "alternate")):
                    for v in (0, 1):
                        self.assertEqual(
                            parse(texts[name][2 * j + v], OPEN[i >= N][h], v), list(ev)
                        )
                st = state[j // 2]
                self.assertEqual(
                    answer(src[2 * j], ev),
                    st if st in ("unknown", "conflict") else "yes",
                )
        for text in (
            "Report — A was not loved by B.",
            "Report — A was loved by B. C.",
            "Report — A was loved by " + "B" * 128 + ".",
        ):
            with self.assertRaises(ValueError):
                parse(text, "Report — ", True)

    def test_retry_charged(self):
        log = acquire(
            np.array([[2, 3]]),
            np.array([[3, 1]]),
            lambda i, t: "yes" if t == 3 else "no",
            2,
        )
        self.assertEqual(log, [(0, 2, "no"), (0, 3, "yes")])


if __name__ == "__main__":
    unittest.main()
