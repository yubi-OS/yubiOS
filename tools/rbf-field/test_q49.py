"""Small synthetic Q49 checks, independent of test vectors."""

import unittest

import numpy as np
from group_math import unit
from q45_freeze import Source
from q48_freeze import records
from q48_math import check_lens
from q49_data import TEST, block
from q49_model import CAL, FIT, features, statistics, transform


class Checks(unittest.TestCase):
    def test_axis(self):
        q = np.array([[1.0, 0.0, 0.0]])
        for d in (np.zeros((1, 3)), np.array([[0.0, 1.0, 0.0]])):
            self.assertFalse(statistics(d, q)[1][0])
        x = np.array([[1.0, 2.0, 3.0]])
        a, _ = statistics(x, q)
        b, _ = statistics(-3 * x, q)
        np.testing.assert_allclose(b, -a * [1, 3])
        np.testing.assert_allclose(statistics(x[:, ::-1], q)[0][0, 0], 3 / np.sqrt(14))
        P = x.T @ x / (x @ x.T)
        np.testing.assert_allclose(np.sqrt(14) * (P @ q.T) / a[0, 0], x.T)

    def test_frames(self):
        from q49_geometry import axis, finite

        p = np.array([1.0, 0.0, 0.0])
        sample = np.eye(3)
        with self.assertRaises(ValueError):
            finite(-sample, p, 1.0)
        z = finite(sample, p, 1.0)
        np.testing.assert_allclose(finite(sample, p, 5.0), 5 * z)
        report = axis(z * 1e-8, -z * 1e-8)
        self.assertEqual((report["valid"], report["negative"], report["meanAxis"]), (2, 2, 1.0))

    def test_pairs(self):
        from q49_audit import classify

        x = np.repeat(np.arange(10)[:, None], 6, axis=1)
        x[1, 1], x[0, 2], x[1, 2], x[0, 3], x[0, 4], x[1, 5] = 0, 1, 0, 3, -2, -1
        np.testing.assert_array_equal(classify(x)[0][0], np.arange(6))

    def test_bias(self):
        for m, n, h, k in [(3, 1, 2, 2), (3, 1, 4, 0), (-2, 2, 0, 0), (1, 1, 0, 0)]:
            a, b = (m - n) / 2, (m + n) / 2
            gain = abs(b) - abs(b - (h + k) / 2) - (h - k) / 2
            self.assertEqual(min(m - h, k - n), a - abs(b) + gain)

    def test_split(self):
        self.assertFalse({i % 12 for i in FIT if i >= 18} & {i % 12 for i in CAL})
        self.assertEqual(len(CAL), 9)
        for i in TEST:
            rows, events, states, vis = block(i)
            self.assertEqual((len(set(rows)), len(events), len(vis)), (256, 12, 5))
            self.assertEqual(sum(states[j] == "yes" for j in vis), 3)

    def test_grammar(self):
        x = np.eye(2)
        l = np.array([np.eye(2), np.eye(2)])
        np.testing.assert_allclose(transform(x, x, l, l * [1, -1]), np.diag([2.0, 0.0]))

    def test_odd(self):
        rng = np.random.default_rng(42)
        x, k = unit(rng.normal(size=(9, 1024))), unit(rng.normal(size=(3, 4, 1024)))

        def evaluate(bank):
            r = (x @ bank.reshape(-1, 1024).T).reshape(len(x), -1, 2)
            return features(x, bank, r)

        ev, d, t, o = evaluate(k)
        j, f, u, p = evaluate(k[::-1, [2, 3, 0, 1]])
        np.testing.assert_allclose(ev, 2 - j)
        for a, b in [(d, f), (t, -u), (o, -p)]:
            np.testing.assert_allclose(a, b)
        self.assertLess(check_lens(x, k.reshape(-1, 1024), unit(x[0]), 3.0), 1e-12)

    def test_evidence(self):
        _s, e, states, _ = block(0)
        raw = np.random.default_rng(12).normal(size=(100, 1024)).astype("<f4")
        source = Source(raw, records(e, states), e)
        t = 2 * states.index("yes")
        self.assertEqual(source.ask(8 * t, t), "yes")
        self.assertEqual(source.ask(8 * t, t ^ 1), "no")
        self.assertEqual(source.ask(96, 0), "no")
        with self.assertRaises(ValueError):
            raw[1, 0] += 1
            source.ask(1, 0)


if __name__ == "__main__":
    unittest.main()
