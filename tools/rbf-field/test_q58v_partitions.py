import unittest

from q58v_partitions import DESIGNS, pairs, rebuild, reference, report, seal


class PartitionTests(unittest.TestCase):
    def test_analytic(self):
        self.assertEqual(
            seal(), "f8e2650c0adc68f3229e34847d78bee7252b06edfaa7424c5ada7a9a0da6d0e3"
        )
        for (k, choices), (a, b) in zip(
            DESIGNS.values(),
            [(2, 3), (4, 10), (4, 5), (16, 26), (4, 10), (1, 1)],
            strict=True,
        ):
            truth = reference(k, choices)
            binary = set(rebuild(k + len(choices), pairs(truth)))
            self.assertEqual((len(truth), len(binary)), (a, b))
            self.assertEqual(truth, {p for p in binary if len(set(p)) <= k})

    def test_certificates(self):
        for row in report()["designs"].values():
            checks = row["checks"]
            self.assertEqual(checks["correct"], checks["queries"])
            self.assertEqual(checks["replayed"], checks["queries"])
            self.assertEqual(checks["all_queries_exact"], row["blocks"])
            self.assertEqual(checks["pairs_correct"], checks["pairs"])
            self.assertEqual(row["joint"], row["oracle_pairs_and_cap"])
