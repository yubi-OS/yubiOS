"""Input and intervention checks for the independent vector replication."""

import tempfile
import unittest
from collections import Counter
from pathlib import Path

from q53_data import load, sha
from q58v_data import CASES, WAVES, D, stage
from q58v_measure import by_identity, twin


class Validation(unittest.TestCase):
    def test_regenerate_blind_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage(root)
            self.assertEqual(sha(root / "design.json"), sha(D / "design.json"))
            intended = load(root / "worlds.json")
            self.assertEqual(list(intended), list(WAVES))
            for wave, pools in intended.items():
                self.assertEqual(len(pools), 24)
                for rows in pools:
                    self.assertEqual(
                        Counter(r["family"] for r in rows), {k: 2 for k in CASES}
                    )
                    for k in CASES:
                        pair = [r for r in rows if r["family"] == k]
                        self.assertEqual(
                            pair[0]["voice"] == pair[1]["voice"], wave == "matched"
                        )
            self.assertEqual(len(load(root / "inputs.json")), 48)
            for pool in load(root / "inputs.json"):
                self.assertEqual(len(pool), 16)
                self.assertTrue(
                    all(
                        len(r) == 3 and all(isinstance(v, str) for v in r) for r in pool
                    )
                )

    def test_twin(self):
        f = "On Friday morning at North, Iris lent exactly 9 cards to Omar."
        r = "On Friday morning at North, Omar lent exactly 9 cards to Iris."
        actual = "No more than one loan of cards between Omar and Iris occurred on Friday morning at North."
        opts = {0: ["Iris lent 9 cards to Omar."]}
        for family, second, label, other in (
            ("copy", f, "same", "ambiguous"),
            ("open", r, "inconsistent", "distinct"),
        ):
            item = {
                "actual": actual,
                "plan": actual.replace("occurred", "was planned"),
                "claims": [f, r],
                "family": family,
            }
            output = twin([f, second], item, opts)
            self.assertEqual(output["actual"]["source"][1], label)
            for tag in ("plan", "quoted", "absent"):
                self.assertEqual(output[tag]["source"][1], other)
            for record in output.values():
                self.assertEqual(record["source"], record["gold"])
                self.assertEqual(record["list"], ("defer", "defer"))

    def test_identity_denominator(self):
        pool = []
        for family, case in CASES.items():
            for reverse in [False, True]:
                pool.append(
                    {
                        "family": family,
                        "reverse": reverse,
                        "target": case[-1],
                        "relation": {k: case[-1] for k in ("source", "winner", "list")},
                    }
                )
        labels = by_identity([pool])["list"]
        self.assertEqual(
            labels["feasible_positive"],
            {"same -> same": 1, "distinct -> distinct": 4, "ambiguous -> ambiguous": 1},
        )
        self.assertEqual(labels["denial"], {"ambiguous -> ambiguous": 1})
        self.assertEqual(labels["conflict"], {"inconsistent -> inconsistent": 1})


if __name__ == "__main__":
    unittest.main()
