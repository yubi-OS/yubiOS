import unittest

import numpy as np
from q57_clock import coarsen, uncertain


class ClockTests(unittest.TestCase):
    def test_deterministic_disjoint(self):
        edges = {
            (1, 3): {"link": 0.5},
            (0, 1): {"link": 0.5},
            (2, 3): {"link": 0.1},
            (2, 4): {"link": 0.4},
        }
        self.assertEqual(uncertain(5, edges, 4), [0, 1, 2, 4])
        self.assertEqual(uncertain(5, edges, 0), [])
        with self.assertRaises(ValueError):
            uncertain(5, edges, 3)

    def test_stamp_only(self):
        a, b = np.array([1.0, 0.0]), np.array([0.0, 1.0])
        notes = [None, (a, 0.7), (b, -0.3)]
        changed = coarsen(notes)
        self.assertIsNone(changed[0])
        self.assertIs(changed[2][0], a)
        self.assertIs(notes[2][0], b)
        self.assertEqual([x[1] for x in changed[1:]], [0.7, -0.3])
        self.assertEqual(coarsen([None, None]), [None, None])


if __name__ == "__main__":
    unittest.main()
