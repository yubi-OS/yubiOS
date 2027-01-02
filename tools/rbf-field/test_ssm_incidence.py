"""Protect the difference between a relation, its spectra and its projections."""

import json
import unittest
from itertools import product
from math import inf, sqrt

import numpy as np
import ssm_incidence as inc


class TestRelation(unittest.TestCase):
    def test_partition_generator(self):
        for n, count in enumerate((1, 2, 5, 15, 52, 203), 1):
            self.assertEqual(len(set(inc.blocks(n))), count)

    def test_witness_capacity(self):
        atom = ((0,), 1, 2)
        self.assertEqual(
            inc.envelope([atom, atom], (), 2), (("00", True), ("01", True))
        )
        self.assertEqual(inc.envelope([atom, atom], (0,), 2), (("00", True),))
        self.assertEqual(inc.envelope([atom, ((0,), 1, 1)], (), 2), ())
        self.assertEqual(inc.envelope([atom, ((0,), 0, 2)], (0,), 2), ())
        with self.assertRaises(ValueError):
            inc.envelope([((0,), 1, 1.5)], ())

    def test_absence_is_not_contradiction(self):
        self.assertEqual(inc.envelope([((0,), 0, 2)], ()), (("0", False), ("0", True)))
        self.assertEqual(inc.envelope([((0,), 0, 2)], (0,)), (("0", False),))

    def test_hand_example(self):
        j = inc.legacy((0, 3, 5), (False, True))
        self.assertEqual(j, (("011", False), ("011", True), ("012", True)))
        self.assertEqual(inc.witnesses(j), [("011", "012")])
        self.assertEqual(inc.transport((3, 2))["separate"], (3, 3))

    def test_non_golden(self):
        records = [(domain, 1, q) for q in (1, 2) for domain in ((0, 1), (1, 2))]
        j = inc.envelope(records, (), 2)
        self.assertEqual(j, (("0012", True), ("0122", False), ("0123", False)))
        self.assertEqual(inc.witnesses(j), [])
        np.testing.assert_allclose(inc.profile(2, 1, 0)["singular"], (sqrt(2), 1.0))
        self.assertEqual(inc.transport((2, 1, 1))["separate"], (3, 3, 3))

    def test_report_language(self):
        for d in (0, 1):
            for text in inc.phrases((0, 1), d, 1, "routed"):
                self.assertEqual(inc.parse_line(text), ((0, 1), d, 1))
        with self.assertRaises(ValueError):
            inc.parse_line("Toma might have transferred a crate.")

    def test_packets(self):
        for j in [(), (("01", False), ("01", True)), (("00", True), ("01", False))]:
            self.assertEqual(inc.unpack(inc.pack(j)), j)
        for raw in [b'[["0",4]]', b'[["0",1],["0",2]]']:
            with self.assertRaises(ValueError):
                inc.unpack(raw)

    def test_projection_and_minors(self):
        for codes in product((1, 2, 3), repeat=4):
            a = inc.matrix(codes)
            j = tuple((str(i), bool(t)) for i, t in zip(*np.nonzero(a), strict=True))
            x, y, z = (codes.count(i) for i in (1, 2, 3))
            self.assertEqual(len(inc.witnesses(j)), z * (x + y))
            self.assertEqual(round(np.linalg.det(a.T @ a)), x * y + z * (x + y))
            self.assertEqual(inc.transport(codes)["full_svd"], codes)
            self.assertEqual(
                inc.transport(codes)["separate"] == codes, len(set(codes)) == 1
            )

    def test_spectral_ambiguity(self):
        for i in range(4):
            a = np.ones((2, 2))
            a.flat[i] = 0
            np.testing.assert_allclose(
                np.linalg.svd(a, compute_uv=False), [inc.PHI, 1 / inc.PHI]
            )
        self.assertEqual(inc.transport((3, 2))["rank_one_half"], (3, 2))
        self.assertNotEqual(inc.transport((3, 2, 2, 2))["rank_one_half"], (3, 2, 2, 2))

    def test_soft_penalty_never_certifies(self):
        for delta in (0, 1, 2, 4, 1000, inf):
            info = inc.soften(delta)
            self.assertEqual(info["logical_support"], 3 if delta == inf else 4)
            expected = np.linalg.eigvalsh([[1, 1], [1, info["r"]]])
            np.testing.assert_allclose([info["negative"], info["positive"]], expected)
        with self.assertRaises(ValueError):
            inc.soften(-1)

    def test_spectral_walks(self):
        spec = inc.spectrum()
        self.assertLess(spec["relative_power_error"], 1e-12)
        self.assertEqual(spec["composition"]["arithmetic"], [[2, 1], [1, 1]])
        self.assertEqual(spec["composition"]["repeat"], [[1, 1], [1, 0]])
        self.assertEqual(
            spec["composition"]["existential"], [[True, True], [True, True]]
        )
        self.assertEqual(inc.profile(1, 0, 1)["walks10"], [466, 4096])

    def test_complete_recount(self):
        result = inc.run()
        json.dumps(result, allow_nan=False)
        for name, n, c, w, f in [
            ("pilot", 11664, 384, 624, 624),
            ("journal", 6192, 266, 1358, 629),
            ("extended", 10000, 702, 1320, 1024),
        ]:
            item = result[name]
            self.assertEqual(item["counts"]["exact_packets"], n)
            self.assertEqual(item["counts"]["coupled"], c)
            self.assertEqual(item["counts"]["minors"], w)
            self.assertEqual(item["readback"]["full_svd"]["exact_bundles"], n)
            self.assertEqual(item["readback"]["separate"]["false_edges"], f)
        self.assertEqual(result["pilot"]["counts"]["coupled_without_witness"], 0)
        self.assertEqual(result["extended"]["counts"]["coupled_without_witness"], 36)
        self.assertEqual(
            result["pilot"]["soft"]["2"]["rank_test"],
            {"odds_3": 624, "log_odds_6": 552},
        )
