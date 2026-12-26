"""Synthetic Q54 invariants. No service, private data or trained weights required."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
import ssm_pair
from q53_model import LABELS, design, features
from q54_constraints import constraints
from q54_model import anchors, classify, extract, fit, score
from q54_scope import scoped


def embeddings(p, h):
    rng = np.random.default_rng(54)
    return {s: rng.normal(size=1024).astype("<f4") for s in ssm_pair.texts(p, h)}


def synthetic_weights():
    """Exercise the real feature path with a small, deterministic hybrid network."""
    v = np.ones((1, 1024))
    z, t = design(features(["P"], ["H"], v, v), "hybrid")
    rng = np.random.default_rng(61)
    hybrid = {
        "zm": np.zeros(z.shape[1]),
        "zs": np.ones(z.shape[1]),
        "wz": rng.normal(size=(z.shape[1], 2)),
        "bz": np.zeros(2),
        "tm": np.zeros(t.shape[1]),
        "ts": np.ones(t.shape[1]),
        "w1": rng.normal(size=(t.shape[1] + 2, 4)),
        "b1": np.zeros(4),
        "w2": rng.normal(size=(4, 4)),
        "b2": np.zeros(4),
        "temperature": 1.0,
        "cut": 0.5,
    }
    # Deliberately select "supported" so both kinds of rule override are visible.
    model = {
        "center": np.zeros(109),
        "spread": np.ones(109),
        "beta": np.zeros((109, 3)),
    }
    model["center"][0] = -2
    model["beta"][0, 0] = 1
    return hybrid, model


class ModelTests(unittest.TestCase):
    def test_training_label_order_and_independent_predictions(self):
        self.assertEqual(LABELS, ("supported", "contradicted", "unknown"))
        x = np.tile(np.column_stack((np.eye(3), np.ones(3))), (5, 1, 1))
        w = fit(x, historical=2)
        result = score(x, w)
        np.testing.assert_array_equal(result.argmax(-1), np.tile(np.arange(3), (5, 1)))
        np.testing.assert_allclose(result.sum(-1), 1)
        np.testing.assert_allclose(score(x[0, 1], w), result[0, 1])
        np.testing.assert_allclose(score(x[::-1, ::-1], w), result[::-1, ::-1])
        np.testing.assert_array_equal(w["beta"][-1], np.zeros(3))
        for invalid in (x[:, :2], np.full_like(x, np.nan)):
            with self.assertRaises(ValueError):
                fit(invalid)

    def test_alternate_claims_never_enter_the_pair(self):
        hybrid, model = synthetic_weights()
        p, h = "Rain fell. Tess carried towels.", "Tess carried towels."
        bank = embeddings(p, h)
        x = extract(p, h, bank, hybrid)
        self.assertEqual(x.shape, (109,))
        self.assertTrue(np.isfinite(x).all())
        result = classify(p, h, bank, hybrid, model)
        self.assertEqual(tuple(result["scores"]), LABELS)
        self.assertFalse(result["verified"])
        bank["Tess had no towels."] = np.full(1024, np.nan)
        bank["Tess owns a car."] = np.zeros(1024)
        np.testing.assert_array_equal(extract(p, h, bank, hybrid), x)
        self.assertEqual(classify(p, h, bank, hybrid, model), result)

    def test_role_reversal_and_passive_order_are_different_cues(self):
        p = "Ada helped Bert."
        self.assertTrue(anchors(p, "Bert helped Ada.")[9])
        passive = anchors(p, "Bert was helped by Ada.")
        self.assertTrue(passive[13])
        self.assertFalse(passive[9])
        self.assertFalse(anchors(p, p)[9])


class ConstraintTests(unittest.TestCase):
    def test_absence_conflict_and_support(self):
        p = "The box holds at least 4 coins and the box holds at most 6 coins."
        for h, expected in [
            ("The box holds 3 coins.", "contradicted"),
            ("The box holds 5 coins.", "unknown"),
            ("The bag holds 3 coins.", "unknown"),
            ("The box holds 3 rings.", "unknown"),
            ("The box holds fewer than 7 coins.", "supported"),
        ]:
            result = constraints(p, h)
            self.assertEqual(result["prediction"], expected, h)
            self.assertFalse(result["verified"])

    def test_event_keys_and_interval_witnesses(self):
        p = "Mira packed at least 4 jars. Mira packed at most 7 jars. Mira sold 9 jars."
        for h, verdict, limits, witnesses in [
            ("6 jars were packed by Mira.", "unknown", [4, 7], {"false": 4, "true": 6}),
            ("Mira packed more than 7 jars.", "contradicted", [4, 7], {"false": 4}),
            ("Mira sold 9 jars.", "supported", [9, 9], {"true": 9}),
            ("Mira bought 9 jars.", "unknown", [0, None], {"true": 9, "false": 0}),
            ("Mira packed 9 tins.", "unknown", [0, None], {"true": 9, "false": 0}),
            ("Lia packed 9 jars.", "unknown", [0, None], {"true": 9, "false": 0}),
        ]:
            out = scoped(p, h)
            self.assertEqual(out["prediction"], verdict, h)
            self.assertEqual(out["trace"]["intersection"], limits)
            self.assertEqual(out["trace"]["witnesses"], witnesses)
            self.assertFalse(out["verified"])

    def test_strict_and_inclusive_endpoints(self):
        for bound, expected in [
            ("over 4", [5, None]),
            ("under 4", [0, 3]),
            ("no more than 4", [0, 4]),
            ("no fewer than 4", [4, None]),
            ("from 2 to 4", [2, 4]),
            ("precisely 4", [4, 4]),
        ]:
            for fn in (constraints, scoped):
                out = fn(f"The box holds {bound} coins.", "The box holds 4 coins.")
                self.assertEqual(out["trace"]["intersection"], expected, bound)

    def test_exhaustive_small_bounds_against_integer_enumeration(self):
        # Every closed or right-unbounded interval with endpoints in 0..4.
        # The extra integer 5 represents the entire tail beyond all endpoints.
        cases = {}
        for lo in range(5):
            cases[f"at least {lo}"] = set(range(lo, 6))
            for hi in range(lo, 5):
                cases[f"between {lo} and {hi}"] = set(range(lo, hi + 1))
        for p, domain in cases.items():
            for h, target in cases.items():
                yes, no = domain & target, domain - target
                expected = (
                    "unknown" if yes and no else "supported" if yes else "contradicted"
                )
                with self.subTest(p=p, h=h):
                    for fn, prefix in (
                        (constraints, "The bin contains"),
                        (scoped, "Mira packed"),
                    ):
                        result = fn(f"{prefix} {p} jars.", f"{prefix} {h} jars.")
                        self.assertEqual(result["prediction"], expected)
                        if fn is scoped:
                            witnesses = result["trace"]["witnesses"]
                            self.assertEqual(
                                witnesses.get("true"), min(yes, default=None)
                            )
                            self.assertEqual(
                                witnesses.get("false"), min(no, default=None)
                            )

    def test_order_paths_are_directed_and_axis_specific(self):
        for p, same, reverse, elsewhere in [
            (
                "June preceded May. July followed May.",
                "June before July.",
                "June after July.",
                "June north of July.",
            ),
            (
                "Ada is west of Bo. Cy is east of Bo.",
                "Cy east of Ada.",
                "Cy west of Ada.",
                "Cy left of Ada.",
            ),
            (
                "A north of B. C south of B.",
                "A north of C.",
                "C north of A.",
                "A west of C.",
            ),
        ]:
            for h, key, label in (
                (same, "forward", "supported"),
                (reverse, "reverse", "contradicted"),
                (elsewhere, None, "unknown"),
            ):
                out = constraints(p, h)
                self.assertEqual(out["prediction"], label, h)
                if key:
                    self.assertEqual(len(out["trace"][key]), 3)
                else:
                    self.assertIsNone(out["trace"]["forward"])
                    self.assertIsNone(out["trace"]["reverse"])

    def test_unparsed_mixed_and_impossible_inputs_abstain(self):
        query = "The bin holds 3 coins."
        for p, h in [
            ("A before B. B before C. C before A.", "A before B."),
            ("A before A.", "A before B."),
            ("A before B.", "A before A."),
            ("A before B and it might rain.", "A before B."),
            (query + " It might rain.", query),
            (query, "Perhaps the bin holds 3 coins."),
            (query, query + " " + query),
            (query, "The bin holds between 4 and 2 coins."),
            ("The bin holds fewer than 0 coins.", query),
            ("The bin holds at most 2 coins. The bin holds 3 coins.", query),
            ("The bin holds between 4 coins.", query),
            ("x" * 4097, query),
        ]:
            for fn in (constraints, scoped):
                self.assertIsNone(fn(p, h), (fn.__name__, p, h))
        self.assertIsNone(
            scoped("Mira packed 3 jars but Mira packed 5 jars.", "Mira packed 4 jars.")
        )
        self.assertIsNone(scoped("Mira expected 5 jars.", "Mira packed 4 jars."))

    def test_strict_scope_does_not_collapse_events(self):
        from q54_strict import strict

        self.assertIsNone(
            strict(
                "The bin holds 2 balls. Alpha follows beta.", "The bin listed 3 balls."
            )
        )
        self.assertEqual(
            strict("A bin holds 1 ball.", "The bin holds 2 balls.")["prediction"],
            "contradicted",
        )
        self.assertEqual(
            strict("A bin holds 2 balls.", "The bin listed 3 balls.")["prediction"],
            "unknown",
        )


class PairTests(unittest.TestCase):
    def setUp(self):
        self.hybrid, self.model = synthetic_weights()

    def test_exact_and_compact_readback(self):
        p, h = "Nia met Zoë.  José called.\nJosé called.", "Nia met Zoë."
        bank = embeddings(p, h)
        self.assertEqual(ssm_pair.texts(p, h), [p, h, "José called."])
        for compact in (False, True):
            payload = ssm_pair.write_pair(p, h, bank, compact)
            passage, claim, restored = ssm_pair.read_pair(payload)
            self.assertEqual((passage, claim), (p, h))
            self.assertEqual(set(restored), set(bank))
            for s, x in bank.items():
                if compact:
                    self.assertLessEqual(
                        np.max(abs(restored[s] - x)), np.max(abs(x)) / 65534 + 1e-6
                    )
                else:
                    self.assertEqual(restored[s].tobytes(), x.tobytes())
            out = ssm_pair.infer(payload, self.hybrid, self.model)
            self.assertEqual(
                out["learned"], classify(p, h, restored, self.hybrid, self.model)
            )
            self.assertIsNone(out["constraints"])
            self.assertFalse(out["verified"])

    def test_duplicate_strings_and_rejected_inputs(self):
        p = "Same."
        bank = embeddings(p, p)
        payload = ssm_pair.write_pair(p, p, bank)
        self.assertEqual(ssm_pair.read_pair(payload)[:2], (p, p))
        for invalid in (b"", payload[:-1], payload + b"x"):
            with self.assertRaises(ValueError):
                ssm_pair.read_pair(invalid)
        for bad in (None, " ", 1):
            with self.assertRaises(ValueError):
                ssm_pair.texts(p, bad)
        for bad in (
            np.ones(1024),
            np.ones(128, dtype="<f4"),
            np.full(1024, np.nan, dtype="<f4"),
        ):
            with self.assertRaises(ValueError):
                ssm_pair.write_pair(p, p, {p: bad})
        with self.assertRaises(KeyError):
            ssm_pair.write_pair("One. Two.", p, bank)
        with self.assertRaises(ValueError):
            ssm_pair.infer(payload, self.hybrid, self.model, logic="false")

    def test_inference_retains_both_decisions(self):
        for p, h, logic, label in [
            ("A before B.", "B before A.", True, "contradicted"),
            ("A before B.", "B before C.", True, "unknown"),
            ("Mira packed 3 jars.", "Mira sold 4 jars.", "scoped", "unknown"),
        ]:
            payload = ssm_pair.write_pair(p, h, embeddings(p, h))
            base = ssm_pair.infer(payload, self.hybrid, self.model)
            out = ssm_pair.infer(payload, self.hybrid, self.model, logic)
            self.assertEqual(base["decision"], "supported")
            self.assertEqual(out["learned"], base["learned"])
            self.assertEqual(out["decision"], label)
            self.assertEqual(out["constraints"]["prediction"], label)
            self.assertFalse(out["verified"])

    def test_offline_scoped_command(self):
        p, h = "Mira packed 3 jars.", "Mira sold 4 jars."
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            np.savez(root / "hybrid.npz", **self.hybrid)
            np.savez(root / "contrast.npz", **self.model)
            record = root / "sample.sse"
            record.write_bytes(ssm_pair.write_pair(p, h, embeddings(p, h)))
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                status = ssm_pair.main(
                    ["read", str(record), "--weights", directory, "--scoped"]
                )
        self.assertEqual(status, 0)
        out = json.loads(stdout.getvalue())
        self.assertEqual(out["decision"], "unknown")
        self.assertEqual(out["constraints"]["trace"]["event"], ["mira", "sold", "jars"])


if __name__ == "__main__":
    unittest.main()
