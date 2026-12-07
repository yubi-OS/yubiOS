"""Replay the published profile and reject wrong frames and anonymous readings."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

import torch

from decoder import checked_readings, decode

DATA = Path(__file__).resolve().parents[2]/"papers/data/rbf-field"


class TestProfile(unittest.TestCase):
    def test_published_example_and_negative_controls(self):
        checkpoint = DATA/"decoder-checkpoint.pt"
        ck = torch.load(checkpoint, map_location="cpu", weights_only=True)
        profile = json.loads((DATA/"decoder-example-profile.json").read_bytes())
        saved = json.loads((DATA/"live-decoder.json").read_bytes())["predictions"]
        expected = next(r["compressed"] for r in saved if r["term"]=="MedicalEvidenceLevel")
        self.assertEqual(decode(checkpoint, profile, profile=True)["direct"], expected)
        with self.assertRaises(ValueError):
            checked_readings(checkpoint, ck, profile["readings"])
        with self.assertRaises(ValueError):
            decode(DATA/"decoder-256.pt", profile, profile=True)
        for key,value in [("gamma",profile["gamma"]*2),("landmark_terms",profile["landmark_terms"][::-1]),
                          ("readings",profile["readings"][::-1]),("readings",[0.0]*64),("readings",[[1.0]*64])]:
            changed = deepcopy(profile)
            changed[key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                checked_readings(checkpoint, ck, changed)


if __name__ == "__main__":
    unittest.main()
