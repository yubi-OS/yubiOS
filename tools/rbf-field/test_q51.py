"""No network or evaluation data required."""

import unittest

import numpy as np
from coverage_audit import claim
from q45_freeze import Source
from q48_model import load
from q51_data import N, block
from q51_freeze import decisions, policy
from q51_model import D, features, margin, schedule, slots


class Q51(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(511)

        def unit(*shape):
            a = rng.normal(size=(*shape, 1024))
            return a / np.linalg.norm(a, axis=-1, keepdims=True)

        self.k = unit(5, 20)
        self.x = unit(17)
        self.means = unit(2)
        self.model = load(D / "model.json")

    def test_singleton_and_slots(self):
        for i, name in enumerate(["projected", "shrink"]):
            fit = self.model["fit"][i]
            f, m, _ = decisions(self.x, self.k, self.means, fit, name, bool(i))
            k = self.k[
                :,
                [2, 3, 0, 1, 8, 9, 10, 11, 4, 5, 6, 7, 16, 17, 18, 19, 12, 13, 14, 15],
            ]
            flipped = features(self.x[::-1], k, self.means, i)
            for a in fit:
                np.testing.assert_allclose(
                    m[a], -margin(flipped, fit, a)[::-1], atol=1e-12
                )
            for j, x in enumerate(self.x):
                one = features(x[None], self.k, self.means, i)
                self.assertAlmostEqual(m[name][j], margin(one, fit, name)[0], places=12)
                self.assertEqual(f["event"][j], one["event"][0])

    def test_collapsed(self):
        for k in (self.k[:0], self.k[:, :19]):
            with self.assertRaises(ValueError):
                features(self.x, k, self.means)
        for k in (np.zeros_like(self.k), np.repeat(self.k[:1], 5, axis=0)):
            f = features(self.x, k, self.means)
            self.assertTrue((slots(f, f["base"]) == -1).all())
        f = features(self.x, self.k, self.means)
        self.assertTrue((slots(f, f["m"] - f["m"]) == -1).all())
        self.assertEqual(schedule([0, 1], [-1, -1], [0, 1], 2), [])

    def test_margin_identity(self):
        m = np.array([[4.0, 2.0], [-2.0, -4.0], [-1.0, 1.0], [1.0, -1.0], [0.0, 0.0]])
        for adj in (m, m - m, m - m.mean(1, keepdims=True), m - np.array([0.3, -0.2])):
            b, s = adj.mean(1), (adj[:, 0] - adj[:, 1]) / 2
            self.assertTrue(
                np.array_equal((adj[:, 0] > 0) & (adj[:, 1] < 0), s > abs(b))
            )
        self.assertTrue(
            np.all(
                abs(
                    np.sum(
                        (self.k[:, 1] + self.k[:, 3]) * (self.k[:, 1] - self.k[:, 3]), 1
                    )
                )
                < 1e-12
            )
        )

    def test_protocol(self):
        self.assertEqual(N, self.model["N"])
        for i in range(N):
            _, _, state, ids, y, first, _ = block(i)
            self.assertEqual({y[j] for j in first}, set(range(12)))
            self.assertEqual(len({t // 2 for t in y[136:]}), 6)
            self.assertEqual(sum(state[t // 2] == "yes" for t in ids), 6)
            s = np.arange(142) % 10
            p = policy(np.arange(142), s, s, first, i)
            self.assertEqual(len(p["oneway"]["choices"]["new"]), 5)
            for b in (8, 12, 16):
                for c in (0, 1, 2):
                    self.assertEqual(len(p[f"cost{b}_{c}"]["rows"]) + c, b)

    def test_verifier(self):
        events = [("A", "called", "B"), ("B", "called", "A")]
        a, b = map(claim, events)
        x = self.x[:5].astype("<f4")
        src = Source(x, [[a], [a], [a, b], [], [claim(events[0], True)]], events)
        self.assertEqual(
            [src.ask(j, k) for j, k in enumerate([0, 1, 0, 0, 0])],
            ["yes", "no", "conflict", "unknown", "no"],
        )
        self.assertEqual(list(src.sent), [0])
        x[0] = x[1]
        with self.assertRaises(ValueError):
            src.ask(0, 1)
        src.ask.cache_clear()

    def test_reference_offsets(self):
        from q51_ontology import offsets

        mu = np.array([[0.25, 0.0, 0.0], [0.0, 0.5, 0.0], [0.0, 0.0, 0.5]])
        b, phi = offsets(mu)
        self.assertAlmostEqual(b[0, 1], -0.125)
        self.assertEqual(b[1, 2], 0)
        self.assertAlmostEqual(phi.sum(), 0)
        self.assertTrue(np.allclose(b, -b.T))
        self.assertTrue(np.allclose((b - phi[:, None] + phi[None, :]).sum(1), 0))

    def test_mass_preserves_empty_event(self):
        from q51_geometry import redistribute

        joint = np.array([[[0.0, 0.0], [0.2, 0.8]], [[0.3, 0.1], [0.5, 0.1]]])
        mass = joint.sum(2)
        after = redistribute(joint, mass, np.array([0, 1]), np.array([1.0, 0.0]))
        self.assertTrue(np.array_equal(after[0], joint[0]))
        self.assertTrue(np.allclose(after[1, 1], [0.3, 0.3]))
        self.assertTrue(np.allclose(after.sum(2), mass))

    def test_penalty_suppresses_disagreement(self):
        from q51_model import fit

        rng = np.random.default_rng(42)
        x = rng.normal(size=(120, 2, 17))
        pair = x[:, :, 0] + 0.1 * rng.normal(size=(120, 2))
        model = fit(pair, x)

        def variation(arm):
            return np.linalg.norm(np.diff(x[:, :, :12] @ model[arm], axis=1))

        self.assertLess(variation("context"), variation("free"))

    def test_paired_audit_preserves_physical_roster(self):
        from q51_audit import paired

        for i in (0, 48, 128, N - 1):
            items = block(i)[-1]
            for fixed_position in (False, True):
                p, r = paired(i, fixed_position)
                self.assertEqual(p.shape, (24, 2))
                self.assertEqual(r.shape, (3, 2))
                for j, k in p:
                    a, b = items[j], items[k]
                    self.assertEqual(a[1] ^ 1, b[1])
                    self.assertEqual(a[2:4], b[2:4])
                    self.assertEqual(a[-1] == b[-1], fixed_position)
                    self.assertEqual(
                        a[0].split(" met,")[0] == b[0].split(" met,")[0],
                        not fixed_position,
                    )

    def test_receiver_cannot_consume_opposite(self):
        fit = self.model["fit"][1]
        a = features(self.x, self.k, self.means, True)
        changed = self.x.copy()
        changed[1:] *= -1
        b = features(changed, self.k, self.means, True)
        for arm in fit:
            self.assertAlmostEqual(
                margin(a, fit, arm)[0], margin(b, fit, arm)[0], places=12
            )


if __name__ == "__main__":
    unittest.main()
