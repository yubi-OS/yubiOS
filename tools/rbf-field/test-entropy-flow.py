"""Cross-check the two saved SSM reports against Q45 and independent identities."""

import unittest
import numpy as np
from numpy.testing import assert_allclose
from entropy_audit import OUT, ROOT, load


class FlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.flow = load(OUT / "flow.json")
        cls.data = load(OUT / "ledger.json")
        cls.receivers = load(ROOT / "receivers.json")["scores"]

    def test_balanced_channel(self):
        for name, rec in self.receivers.items():
            a = self.data["balanced"][name]
            p = rec["pairs"]
            self.assertEqual(a["exact"] * 4, rec["ceiling"])
            self.assertEqual(a["exact"], 2 * p["both"] + p["collapsed"])
            self.assertEqual(a["flip"], 2 * p.get("flipped", 0) + p["collapsed"])
            self.assertAlmostEqual(a["loss"], p["collapsed"] / 36)
            self.assertAlmostEqual(a["distortion"], a["flip"] / 72)

    def test_schedules(self):
        for key, a in self.data["schedules"].items():
            arm, cap = key.split("-")
            self.assertLessEqual(a["checks"], int(cap))
            self.assertEqual(a["verified"] + a["abstained"], 480)
            self.assertGreaterEqual(a["transcriptGain"], 0)
            for name, row in a["receivers"].items():
                self.assertEqual(row["preserved"] + row["reversed"], a["verified"])
                self.assertGreaterEqual(row["loss"], 0)
                if cap == "240":
                    self.assertEqual(row["preserved"], self.receivers[name][arm])
                elif cap == "0":
                    assert_allclose(row["bits"], 0)

    def test_chart_and_paths(self):
        a = self.flow["partitions"]
        for k in range(1, 9):
            p = a[f"prefix{k}"]
            self.assertEqual(p["cells"], self.flow["chart"]["held"][k])
            self.assertAlmostEqual(
                p["semantic"] + p["joint"] - p["voice"], np.log2(120)
            )
            self.assertAlmostEqual(p["voice"] + p["voiceLeak"], 1)
            self.assertAlmostEqual(p["joint"], p["event"] + p["direction"] + p["voice"])
        for name, path in self.flow["transport"]["paths"].items():
            self.assertTrue((np.diff(path["bits"]) <= 0).all())
            self.assertEqual(path["before"], self.data["readers"][name]["exact"])
            self.assertEqual(
                path["before"] + path["repaired"] - path["harmed"], path["after"]
            )

    def test_grid(self):
        for tag in ("native", "lens", "doubleLens"):
            a = self.flow[tag]
            old = None
            for g in a["grid"].values():
                self.assertAlmostEqual(sum(g["terms"][:3]), g["terms"][3])
                if old:
                    self.assertLessEqual(g["terms"][3], old["terms"][3])
                    self.assertEqual(
                        g["correct"] - old["correct"], g["repaired"] - g["harmed"]
                    )
                self.assertGreaterEqual(g["heat"], 0)
                old = g
            for probe in a["gaussian"].values():
                self.assertLessEqual(probe["directionBits"], probe["inputBits"])
                self.assertLess(probe["maxError"], 1e-6)

    def test_frontier(self):
        points = list(self.data["rateDistortion"].values())
        self.assertTrue((np.diff([a["distortion"] for a in points]) < 0).all())
        self.assertTrue((np.diff([a["bits"] for a in points]) > 0).all())
        for k, a in self.data["readers"].items():
            self.assertEqual(a["missingOffers"], 96)
            self.assertAlmostEqual(a["eventOnly"]["semantic"], np.log2(48))
            self.assertAlmostEqual(
                a["directed"]["objective"], self.data["bottleneck"]["2"]["values"][k]
            )


if __name__ == "__main__":
    unittest.main()
