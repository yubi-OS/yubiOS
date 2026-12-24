"""No cloud calls. Fixtures cover audit counterexamples, role symmetry and accounting."""
import unittest
import numpy as np
from q48_audit import text_control
from q48_data import FIT, CAL, TEST, FAMILIES, block, names
from q48_model import joint, unit, key_features
from q48_math import counterexamples, move, share, ladder, check_lens, factorial
from q48_information import gaussian_control, rd
from q48_freeze import records
from q45_freeze import answer
from entropy_math import processing


class Corrections(unittest.TestCase):
    def test_forced_flip(self):
        c = counterexamples()
        self.assertGreater(min(c["forcedChord"]), 1)
        self.assertEqual(c["safeGain"], 0)
        for a in (np.ones((2, 8)), np.zeros((2, 8))):
            y, gain = move(a, lambda v: v, np.zeros(8))
            np.testing.assert_array_equal(y, a)
            self.assertTrue((gain == 0).all())

    def test_rank(self):
        self.assertEqual(share([0, 0, 4]), 1)
        self.assertEqual(share([2, 1, 0]), 1)
        self.assertAlmostEqual(share(np.ones(10)), .2)
        self.assertGreater(share([1.9, 1.1, 1.1, .9]), share([1.1, 1.1, .9, .9]))
        with self.assertRaises(ValueError):
            share([0, 0])

    def test_prefix_bound_is_binary(self):
        self.assertEqual(ladder(np.array([[0, 0], [0, 1]])), ([1, 1, 2], 0))
        self.assertGreater(np.log2(len(np.unique([-1., 0., 1.]))), 1)
        self.assertAlmostEqual(2**-.5, np.sqrt(.5))

    def test_lens_equivalence(self):
        rng = np.random.default_rng(4)
        x = unit(rng.normal(size=(13, 1024)))
        for s in (.5, 1, 7.1, 14.2):
            self.assertLess(check_lens(x[:6], x[6:], unit(x.mean(0)), s), 1e-12)

    def test_simplex(self):
        rng = np.random.default_rng(921)
        p, a, b = rng.uniform(size=(3, 1000))
        q = joint(p, a, b)
        np.testing.assert_allclose(q[:, 2]+q[:, 3], p)
        np.testing.assert_allclose(q[:, 1]-q[:, 2], q[:, 1]+q[:, 3]-p)
        self.assertTrue((q[:, 1]+q[:, 2] <= 1).all())
        with self.assertRaises(ValueError):
            joint(.4, 1.1, .2)

    def test_information_preserving_reversal(self):
        y = np.arange(16)
        np.testing.assert_allclose(processing(y, y, y ^ 1), [4, 4])
        self.assertFalse((y == y ^ 1).any())
        self.assertEqual(len(rd()), 2)
        z = np.random.default_rng(9).normal(size=(3, 2, 2, 2, 2))
        self.assertLess(gaussian_control(z)["matched"][1], 1e-6)


class Design(unittest.TestCase):
    def test_no_leak(self):
        self.assertEqual(len(set(names()[:216])), 216)
        self.assertEqual(len(set(" ".join(FAMILIES).replace("|", " ").split())), 72)
        self.assertTrue(set(FIT).isdisjoint(CAL) and set(TEST).isdisjoint([*CAL, *FIT]))
        for i in range(54):
            data, events, states, visible = block(i)
            self.assertEqual(len(visible), 5)
            self.assertEqual(len(data["queries"]), 100)
            self.assertTrue(all(states[j] != "missing" for j in visible))
            for j, s in enumerate(data["queries"][:96]):
                a, v, b = events[j//8]
                self.assertEqual(text_control(s, events), j//8)
                self.assertEqual(s.index(a) > s.index(b), bool(j % 2))
                self.assertEqual(" by " in s, bool(j//2 % 2))
                self.assertFalse(any(key in s for key in data["synonyms"]))

    def test_order_design(self):
        z = np.arange(16)
        X = (-1.)**((z[:, None] >> np.arange(4)) % 2)
        last, voice, opening, direction = X.T
        order = last*direction
        self.assertEqual(order @ (direction*voice), 0)
        u = np.zeros((16, 1024))
        u[:, 0] = order
        self.assertEqual(factorial(u).argmax(), 9)

    def test_source(self):
        _, events, states, visible = block(0)
        r = records(events, states)
        for j in range(96):
            t = j//8
            expected = states[t//2]
            if expected != "missing":
                self.assertEqual(answer(r[j], events[t]), expected)
            if expected == "yes":
                self.assertEqual(answer(r[j], events[t ^ 1]), "no")
        self.assertTrue(all(answer(c, e) != "yes" for c in r[96:] for e in events))

    def test_key_geometry_reorders(self):
        k = unit(np.random.default_rng(0).normal(size=(5, 4, 1024)))
        f = key_features(k)
        np.testing.assert_allclose(f[::-1], key_features(k[::-1, [2, 3, 0, 1]]))


if __name__ == "__main__":
    unittest.main()
