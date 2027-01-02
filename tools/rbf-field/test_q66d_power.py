"""Prospective design arithmetic, not a human study."""

import numpy as np
import pytest
from q53_data import load
from q66_holdout import paired_bounds, preservation
from q66d_power import (
    CASES,
    DEST,
    GROUPS,
    GUARD,
    LOOKS,
    RANK,
    SAFETY,
    SEED,
    TAIL,
    counts,
    nonpositive_draws,
    plan,
    simulate,
    summarize,
)


def test_plan_locked_and_incomplete():
    p = plan()
    assert p["status"] == "blocked before scoring"
    assert p["development_power_sha256"] is None
    assert all(
        row["status"] == "unopened" and row["input_sha256"] is None
        for row in p["looks"]
    )
    assert 12 * len(LOOKS) * TAIL == pytest.approx(0.05)
    assert RANK == 42 and GUARD == 11
    assert 1 - TAIL ** (1 / SAFETY) <= 0.01 < 1 - TAIL ** (1 / (SAFETY - 1))


def test_same_decisions_as_pooled_ratios_on_equal_denominators():
    rng = np.random.default_rng(55)
    groups = []
    deltas = []
    for n, labels in zip((12, 16, 21), GROUPS, strict=True):
        group = {}
        outcomes = []
        for name in labels:
            wins = rng.random((n, 3)) < np.array([0.85, 0.35, 0.7])
            # One true fact and one output per cluster. Use strict F1 totals.
            group[name] = np.stack(
                [2 * wins, 2 * np.ones_like(wins, dtype=int)], axis=-1
            )
            outcomes.append(wins[:, :1].astype(int) - wins[:, 1:])
        groups.append(group)
        deltas.append(np.stack(outcomes, axis=1)[:, None, :, :])
    for i in LOOKS:
        boot = np.random.default_rng(SEED + i)
        actual = np.vstack([(nonpositive_draws(boot, d) < RANK)[0] for d in deltas])
        expected = paired_bounds(groups, i, len(LOOKS), SEED + i)
        np.testing.assert_array_equal(
            actual, np.array([expected[k] for g in GROUPS for k in g]) > 0
        )


def test_failures_cannot_be_pooled_across_looks_or_gates():
    t = np.ones((4, 2, 6, 2), dtype=bool)
    t[0, 0, 2, 1] = False
    t[1, 1, 1, 0] = False
    common = np.array([True, True, False, True])
    safety = np.zeros((4, 2))
    safety[3, 0] = 0.999
    result = summarize(t, common, safety)
    assert [x["success"] for x in result["each_look"]] == [3, 3]
    a = result["joint_at_family_failure_probability"]
    assert a["0.0"]["conditional"]["success"] == 2
    assert a["0.0"]["with_shared_regression_risk"]["success"] == 1
    assert a["0.001"]["with_shared_regression_risk"]["success"] == 0
    assert counts(np.zeros(1024, dtype=bool))["mc95"][1] > 0


def test_rejects_bad_sizes_and_nonbinary_shortcut():
    with pytest.raises(ValueError, match="panel size"):
        simulate(0, "short", 64, 100, 25, 0.05, 1)
    with pytest.raises(ValueError, match="invalid cluster"):
        nonpositive_draws(np.random.default_rng(1), np.full((6, 1, 1, 2), 0.5))


def test_saved_sensitivity():
    data = load(DEST)
    assert plan() == data["ledger"]
    assert preservation() == data["historical_intervals"]
    assert [x["case"] for x in data["sensitivity"]] == [x[0] for x in CASES]
    for run in data["sensitivity"]:
        base = run["nominal"]
        guard = run["guard"]
        assert np.all(
            np.array(guard["per_look_by_endpoint_and_control"])
            <= np.array(base["per_look_by_endpoint_and_control"])
        )
        for output in (base, guard):
            gate = output["joint_at_family_failure_probability"]
            assert (
                gate["0.001"]["conditional"]["rate"]
                <= gate["0.0"]["conditional"]["rate"]
            )
            assert gate["0.0"]["conditional"]["rate"] <= min(
                x["rate"] for x in output["each_look"]
            )
