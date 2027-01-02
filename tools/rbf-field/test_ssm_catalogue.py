"""G3.2 regression tests on table labels, odd phases and multiplicities."""

import json
import unittest
from itertools import product

import numpy as np
import ssm_catalogue as cat


class TestCatalogue(unittest.TestCase):
    def test_all_two_by_two_tables(self):
        for bits in product((0, 1), repeat=4):
            a = np.array(bits).reshape(2, 2)
            row = cat.inspect_matrix(a)
            hard = row["hard"]
            self.assertEqual(hard["rank"], np.linalg.matrix_rank(a))
            self.assertEqual(hard["zero_modes"], 4 - 2 * hard["rank"])
            self.assertEqual(hard["phase_free_lost"], sum(bits))
            self.assertEqual(hard["added"], 0)
            self.assertEqual(row["finite"]["added"], 4 - sum(bits))
            self.assertTrue(row["finite"]["midpoint_exact"])
            self.assertEqual(row["uniform"]["midpoint_exact"], all(bits))
            self.assertEqual(row["uniform"]["rank"], 1)
            for k in cat.WEIGHTS:
                self.assertLess(row[k]["max_error"], 1e-10)
            json.dumps(row, allow_nan=False)

    def test_void_tables(self):
        for a in [[], np.empty((0, 3)), [[], []], np.zeros((17, 4))]:
            row = cat.inspect_matrix(a)
            self.assertEqual(row["hard"]["zero_modes"], sum(row["shape"]))
            self.assertEqual(row["hard"]["rank"], 0)
            self.assertEqual(row["hard"]["singular_values"], [])
            self.assertEqual(row["edges"], 0)

    def test_reject_malformed(self):
        for bad in [0, [0, 1], [[1], [1, 0]], [[2]], [[0.1]], [[np.nan]], [["1"]]]:
            with self.assertRaises(ValueError):
                cat.inspect_matrix(bad)

    def test_repeated_singular_values(self):
        a = np.ones((3, 3)) - np.eye(3)
        self.assertEqual(cat.inspect_matrix(a)["hard"]["singular_values"], [2, 1, 1])
        # Two copies of each of the same three indicators, out of order.
        a = np.eye(4)[[0, 2, 1, 0, 1, 2]]
        row = cat.inspect_matrix(a)["hard"]
        self.assertEqual(row["zero_modes"], 4)
        np.testing.assert_allclose(row["singular_values"], [np.sqrt(2)] * 3)

    def test_non_golden_many_bindings(self):
        a = [[1, 0], [0, 1], [1, 0], [1, 0]] * 256
        row = cat.inspect_matrix(a)["hard"]
        self.assertEqual(row["zero_modes"], 1022)
        np.testing.assert_allclose(row["singular_values"], [np.sqrt(768), 16])

    def test_signed_direct_power(self):
        # Q58 exclusion rule is symmetric with a negative second eigenvalue.
        a = np.array([[1, 1], [1, 0]])
        eig, first, folded, error = cat._modes(a)
        np.testing.assert_allclose(eig, [-1 / cat.inc.PHI, cat.inc.PHI])
        np.testing.assert_allclose(first, a, atol=1e-12)
        self.assertFalse(np.allclose(first, folded))
        self.assertLess(error, 1e-12)

    def test_same_modes_different_claim(self):
        first = cat._audit([("q", ("x", "y"), (1, 2))])
        second = cat._audit([("q", ("y", "x"), (1, 2))])
        self.assertEqual(first["counts"], second["counts"])
        self.assertNotEqual(
            first["ordered_table_sha256"], second["ordered_table_sha256"]
        )
        with self.assertRaises(ValueError):
            cat._audit([("q", ("x", "x"), (1, 2))])

    def test_inconsistent_binding_survives(self):
        result = {
            "prediction": "supported",
            "certificate": {
                "trials": [
                    {"key_indices": [0], "result": "inconsistent"},
                    {"key_indices": [1], "result": "supported"},
                ]
            },
        }
        row = cat._binding("q", result, "supported")
        self.assertEqual(row, ("q", ((0,), (1,)), (0, 2)))
        self.assertEqual(cat._audit([row])["counts"]["rows"], 2)
        with self.assertRaises(ValueError):
            cat._binding("q", result, "unknown")

    def test_verified_queries(self):
        for rows in [cat._challenge(), cat._worlds(), cat._partitions()]:
            self.assertEqual(cat._audit([next(rows)])["counts"]["labelled_exact"], 1)


if __name__ == "__main__":
    unittest.main()
