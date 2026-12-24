import unittest
from unittest.mock import Mock
import numpy as np
from q45_freeze import Source, receiver
from q45_policy import acquire, pair, describe, priority


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.c = np.array([[1, 0], [2, 3]])
        self.v = np.array([[0.9, 0.8], [0.7, 0.5]])
        self.row = np.ones((1, 1024), dtype="<f4")
        self.events = [["Amy", "called", "Bo"], ["Bo", "called", "Amy"]]
        self.fact = dict(
            actor="Amy", verb="called", patient="Bo", event="Report", negative=False
        )

    def test_charge_and_stop(self):
        ask = Mock(side_effect=["no", "yes"])
        self.assertEqual(acquire(self.c, self.v, ask, 0), [])
        self.assertEqual(acquire(self.c, self.v, ask, 2), [(0, 1, "no"), (0, 0, "yes")])
        self.assertEqual(ask.call_count, 2)
        ask = Mock(side_effect=["conflict", "unknown"])
        self.assertEqual(len(acquire(self.c, self.v, ask, 4)), 2)
        self.assertEqual(ask.call_count, 2)

    def test_refusal_is_not_confirmation(self):
        src = Source(self.row, [[self.fact]], self.events)
        self.assertEqual(src.ask(0, 1), "no")
        self.assertFalse(src.sent)
        self.assertEqual(src.ask(0, 0), "yes")
        self.assertEqual(src.sent[0][1], "Report — Amy called Bo.")
        neg = dict(self.fact, negative=True)
        for claims, outcome in [
            ([], "unknown"),
            ([self.fact, neg], "conflict"),
            ([neg], "no"),
        ]:
            src = Source(self.row, [claims], self.events)
            self.assertEqual(src.ask(0, 0), outcome)
            self.assertFalse(src.sent)
        src = Source(self.row, [[self.fact]], self.events)
        src.rows[0, 0] = 0
        with self.assertRaises(ValueError):
            src.ask(0, 0)

    def test_exhaustion(self):
        with self.assertRaises(ValueError):
            acquire(self.c * 0, self.v, None, 0)
        self.assertEqual(len(acquire(self.c, self.v, lambda i, k: "no", 20)), 4)
        self.assertEqual(len(acquire(self.c, self.v, lambda i, k: "yes", 20)), 2)

    def test_mask_and_row_independence(self):
        x = np.array([[5.0, 4.0, 7.0, 1.0, 8.0, 9.0], [7.0, 2.0, 5.0, 4.0, 8.0, 9.0]])

        def view(x):
            return describe(
                dict.fromkeys(["a", "b", "c"], x), np.zeros((len(x), 3, 3)), [0, 1]
            )["a"]

        z = view(x)
        for k, v in view(x[:1]).items():
            np.testing.assert_array_equal(z[k][:1], v)
        self.assertEqual(z["first"].tolist(), [2, 0])
        q = np.array([[0.6, 0.3, 0.1], [0.5, 0.1, 0.4]])
        c, q2 = pair(z, q, "learn")
        self.assertEqual(c.tolist(), [[2, 3], [0, 2]])
        v = priority(z, q, q2, "yield", 0.8, 0.5)
        np.testing.assert_allclose(v, [[0.24, 0.375], [0.20, 0.40]])
        with self.assertRaises(ValueError):
            view(x * 0)

    def test_receiver_tie(self):
        self.assertEqual(receiver(self.row, np.ones((2, 4, 1024)), [1]).tolist(), [-1])


if __name__ == "__main__":
    unittest.main()
