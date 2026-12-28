import unittest

from q58v_followup import has_assignment, unanchored, witnesses


class MissingAnchors(unittest.TestCase):
    def test_same_pairs_and_capacity_are_insufficient(self):
        m, n = (0, 1), (0, 2)
        a, b = [m, m, m, n], [m, m, n, n]
        self.assertFalse(has_assignment((0, 1, 2, 0), a))
        self.assertTrue(has_assignment((0, 1, 2, 0), b))
        self.assertTrue(has_assignment((0, 1, 0, 1), a))
        self.assertFalse(has_assignment((0, 1, 0, 1), b))
        self.assertFalse(has_assignment((0, 0), [(0,), (1,)]))

    def test_joint_certificates(self):
        check = unanchored()["designs"]
        for design, n in [("MMMN", 11), ("MMNN", 12)]:
            r = check[design]
            self.assertEqual(
                (r["pair_only"], r["pair_and_cap"], r["possible"]), (15, 14, n)
            )
            self.assertEqual(r["assignment_disagreements"], 0)
            self.assertEqual(r["cases"]["exact"], 8)
            self.assertEqual(r["cases"]["pairs"], 48)

    def test_masked_witnesses(self):
        r = witnesses()
        self.assertEqual(r["minimum"], {0: 24, 2: 24, 3: 96})
        self.assertEqual(r["comparisons"], 1584)


if __name__ == "__main__":
    unittest.main()
