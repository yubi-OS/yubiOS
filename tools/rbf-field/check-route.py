"""Replay Q17 without credentials. Run directly from any working directory."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

import route


class RouteReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Fail if any path, including a fresh supplied-vector batch, goes online.
        guard = patch("route.urllib.request.urlopen", side_effect=AssertionError("network call"))
        guard.start()
        cls.addClassCleanup(guard.stop)
        cls.demo = route.run("demo", audit=True)
        cls.field = route.run("benchmark")
        cls.items = route.load(route.DEMO / "examples.json")
        cls.x = route.archived("source", [r["text"] for r in cls.items])

    def test_archived_counts_and_hashes(self):
        expected = route.load(route.DEMO / "results.json")
        for mode, actual in (("demo", self.demo), ("benchmark", self.field)):
            fixture = expected[mode]
            self.assertEqual(actual["references"], 404)
            self.assertEqual(actual["reference_sha256"], fixture["reference_sha256"])
            self.assertEqual(actual["summary"], fixture["summary"])
            self.assertEqual(actual["stages"].keys(), fixture["stages"].keys())
            for stage, stats in actual["stages"].items():
                other = fixture["stages"][stage]
                self.assertEqual(stats["sha256"], other["sha256"])
                for key in ("power", "cutoff", "packing_chord"):
                    self.assertAlmostEqual(stats[key], other[key], places=10)
                for arm, chart in stats["charts"].items():
                    archived = other["charts"][arm]
                    for key in ("packing", "patterns"):
                        self.assertEqual(chart[key], archived[key])
                    self.assertAlmostEqual(sum(chart["allocated"].values()), len(actual["records"]))
                    for key, value in chart["allocated"].items():
                        self.assertAlmostEqual(value, archived["allocated"][key], places=8)

    def test_separate_labels_decisions_and_returns(self):
        for r, src in zip(self.demo["records"], self.items, strict=True):
            self.assertEqual(src, {k:v for k,v in r.items() if k != "measurements"})
            for stage, view in r["measurements"].items():
                self.assertEqual("generated" in view, stage != "original")
                agree = view["centroid"] == view["native"]["family"] == view["powered"]["family"]
                support = view["native"]["neighbors"][0]["cosine"] >= self.demo["stages"][stage]["cutoff"]
                self.assertEqual(view["suggestion"], view["centroid"] if agree and support else None)
                for arm in route.ARMS:
                    self.assertAlmostEqual(sum(view[arm]["weights"].values()), 1)
                    self.assertEqual(len(view[arm]["pattern"]), 2)
        # Agreement can fail to detect errors. Verify the size of this blind spot.
        missed = [r for r in self.field["records"] if r["measurements"]["original"]["suggestion"]
                  and r["label"] != r["measurements"]["original"]["native"]["family"]]
        self.assertEqual(len(missed), 42)

    def test_label_blind_and_batch_independent(self):
        item = dict(id="item", vector=self.x[0].tolist(), text="</script><script>alert(1)</script>")
        single = route.run("input", [item])
        changed = route.run("input", [dict(item, label="Place"), dict(id="another", vector=self.x[1].tolist())])
        for result in (single, changed):
            view = result["records"][0]["measurements"]["original"]
            original = self.demo["records"][0]["measurements"]["original"]
            self.assertEqual(view["suggestion"], original["suggestion"])
            for arm in route.ARMS:
                self.assertEqual(view[arm]["pattern"], original[arm]["pattern"])
                self.assertEqual(view[arm]["family"], original[arm]["family"])
                np.testing.assert_allclose(view[arm]["pc"], original[arm]["pc"], atol=1e-10)
        self.assertNotIn("correct", single["summary"])
        self.assertEqual(changed["summary"]["correct"], 0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.html"
            route.write_report(single, path)
            html = path.read_text()
            self.assertNotIn(item["text"], html)
            self.assertNotIn("__DATA__", html)
            raw = html.split('id="data">', 1)[1].split("</script>", 1)[0]
            self.assertEqual(json.loads(raw)["records"][0]["text"], item["text"])

    def test_invalid_data(self):
        item = dict(id="x", text="x")
        for rows in ([], [item, item], [dict(item, label="Unknown")], [dict(item, vector=[0]*1024)],
                     [dict(item, vector=[1]*48)], [dict(item, vector=[np.inf]*1024)],
                     [item, dict(id="y", vector=[1]*1024)]):
            with self.assertRaises(ValueError):
                route.run("input", rows)
        with self.assertRaises(ValueError):
            route.archived("native", [r["text"] for r in self.items])


if __name__ == "__main__":
    unittest.main()
