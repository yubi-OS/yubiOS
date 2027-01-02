"""Synthetic controls for order_audit. No vector archive required."""
import unittest
import numpy as np
from order_data import names, rows, VERBS
from order_audit import analyze, contrast, FACTORS, rates, unit
import q48_data


class OrderAudit(unittest.TestCase):
    def test_disjoint(self):
        self.assertFalse(set(VERBS) & set(' '.join(q48_data.FAMILIES).replace('|', ' ').split()))
        self.assertFalse(set(names()) & set(q48_data.names()))
        self.assertEqual(len({s for i in range(36) for s in rows(i)}), 5760)

    def test_actor(self):
        # Independent literal check for both constructions, both directions and each order.
        a, b = names()[:2]
        for offset, pair in [(0, (a, b)), (8, (b, a))]:
            actor, patient = pair
            for start, clauses in [(0, [
                f'{actor} was the one who advised {patient}',
                f'{patient} was the one whom {actor} advised',
                f'{actor} was the one by whom {patient} was advised',
                f'{patient} was the one who was advised by {actor}']), (80, [
                f'the person whom {actor} advised was {patient}',
                f'the person who advised {patient} was {actor}',
                f'the person advised by {actor} was {patient}',
                f'the person by whom {patient} was advised was {actor}'])]:
                pos = start+offset
                self.assertEqual(list(rows(0))[pos:pos+4],
                                 ['During the festival, '+s+'.' for s in clauses])

    def test_factor_axes(self):
        for axis, which in enumerate(FACTORS):
            x = np.ones((1, 2, 2, 2, 2, 1))
            x[:, 1] *= -1
            np.moveaxis(x, axis+2, 0)[1] *= -1
            for factor in FACTORS:
                expected = float(factor == which)
                np.testing.assert_allclose(rates(contrast(x, factor)), [expected, expected])
                np.testing.assert_allclose(rates(contrast(x[:, ::-1], factor)), [expected, expected])

    def test_orthogonal(self):
        x = np.zeros((1, 2, 2, 2, 2, 2))
        x[:, 0] = np.eye(2)
        s = contrast(x, 'mention')
        self.assertEqual(s[2], 4)
        np.testing.assert_allclose(rates(s), [0, .5])

    def test_weighting(self):
        x = np.zeros((2, 2, 2, 2, 2, 1))
        x[0, 0] = 1
        x[1, 0, :, :, 0] = 3
        x[1, 0, :, :, 1] = -3
        s = contrast(x, 'mention')
        np.testing.assert_allclose(rates(s), [.5, .9])
        data = np.tile(s, (36, 2, 3, 1))
        data[0, :, :, 1] = 1
        np.testing.assert_allclose(analyze(data)['transferMinusRelative']['intervals'], 0)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            contrast(np.zeros((1, 2, 2, 2, 2, 2)), 'mention')
        for v in [0, np.inf, np.nan]:
            with self.assertRaises(ValueError):
                unit(np.full(1024, v, '<f4').tobytes(), 1)


if __name__ == '__main__':
    unittest.main()
