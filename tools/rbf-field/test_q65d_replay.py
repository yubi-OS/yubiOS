"""Synthetic integrity checks. No private observations or model calls."""

from copy import deepcopy

import pytest
import q65d_replay as replay
from q53_data import load
from q65d_evidence_test import PAIR, TRIPLE, _split, gates

ARCHIVE = {"warrants.json": "fresh", "attribution.json": "historical"}


def _sample(n, conditions, abstain=False):
    rows = [
        {**{c: c + str(i) for c in conditions}, "fact": {"negative": i % 2 == 0}}
        for i in range(n)
    ]
    predictions = {
        row[c]: [row["fact"]] if c == "asserted" and not abstain else []
        for row in rows
        for c in conditions
    }
    return _split(rows, predictions, conditions)


@pytest.fixture
def report():
    fresh = {
        reader: {
            stage: _sample(48, TRIPLE, reader == "q65c")
            for stage in ("direct", "bound", "passive")
        }
        for reader in ("q65c", "q65d")
    }
    checks = gates(fresh)
    return {
        "inputs": {"warrants": "fresh", "attribution": "historical"},
        "fresh": fresh,
        "development_direct": {r: _sample(24, PAIR) for r in fresh},
        "checks": checks,
        "passed": all(checks.values()),
    }


def test_evidence_and_archive(report):
    replay.check_warrants(report, ARCHIVE)
    with pytest.raises(ValueError, match="input mismatch"):
        replay.check_warrants(report, {**ARCHIVE, "warrants.json": "altered"})


def test_unattainable_joint(report):
    report["fresh"]["q65d"]["bound"]["all"]["complete"] -= 1
    with pytest.raises(ValueError, match="infeasible matched"):
        replay.check_warrants(report, ARCHIVE)


def test_readback_cannot_create_emissions(report):
    table = report["fresh"]["q65d"]["passive"]
    for sign in ("all", "negative"):
        table[sign]["asserted"]["emitted"] += 1
    with pytest.raises(ValueError, match="transport"):
        replay.check_warrants(report, ARCHIVE)


def test_decision_drift(report):
    report["passed"] = False
    with pytest.raises(ValueError, match="decision drift"):
        replay.check_warrants(report, ARCHIVE)


@pytest.mark.parametrize("main", [False, True])
@pytest.mark.parametrize("warrants", [False, True])
def test_joint_requires_both(main, warrants, monkeypatch):
    def original(result, delivery, trial):
        assert trial == replay.TRIAL
        return {"joint": main}

    monkeypatch.setattr(replay, "main_gates", original)
    result = replay.gates({}, {}, {"passed": warrants})
    assert result == {"warrants": warrants, "joint": main and warrants}


@pytest.mark.parametrize("confirmation", [False, True])
def test_unchanged_floors(confirmation):
    # Apply the identical rule to a copy of the historical Q65c public tables.
    result = load(replay.q65_run.FINAL.root / "results.json")
    trial = replay.q65_run.D_CONFIRM if confirmation else replay.TRIAL
    result["guard_regression"]["n"] += 352 if confirmation else 176
    for row in result["counts"].values():
        row["whole"]["q65d"] = row["whole"].pop("q65c")
    result["preservation"] = {
        k.replace("q65c_", "q65d_"): v for k, v in result["preservation"].items()
    }
    before = deepcopy(result)
    replay.check_decisions(result, trial)
    assert result == before
    key = "q65d_clean_vs_q65"
    result["preservation"][key] = not result["preservation"][key]
    with pytest.raises(ValueError, match="preservation"):
        replay.check_decisions(result, trial)


def test_paired_recount():
    # Synthetic comparisons keep the expected shape but have no gains.
    test = {"registry_counts": [[20, 20, 32]] * 16, "gain": 0}
    baseline = {k: {"exact": 320, "direction": 320} for k in replay.TRIAL.arms}
    tests = {k: {"exact": test, "direction": test} for k in replay.TRIAL.arms[:-1]}
    result = {
        "counts": {k: {"whole": baseline} for k in replay.FAMILIES},
        "paired": {k: tests for k in replay.FAMILIES},
    }
    recounted = {"gain": 0, "before": 320, "after": 320, "n": 512}
    audit = {
        "counts": {},
        "paired": {k: {"stock": {"exact": recounted}} for k in replay.FAMILIES},
    }
    replay.check_recount(result, audit)
    recounted["after"] += 1
    with pytest.raises(ValueError, match="paired recount"):
        replay.check_recount(result, audit)


def test_confirmation_warrant_recount(report):
    for key in ("fresh", "development_direct"):
        report[key]["original"] = deepcopy(report[key]["q65c"])
    replay.check_warrants(report, ARCHIVE, confirmation=True)
    report["fresh"]["original"] = deepcopy(report["fresh"]["q65d"])
    with pytest.raises(ValueError, match="decision drift"):
        replay.check_warrants(report, ARCHIVE, confirmation=True)


def test_confirmation_uses_fresh_root_and_larger_archive():
    trial = replay.q65_run.D_CONFIRM
    primary = replay._panel(replay.TRIAL)
    confirmation = replay._panel(trial)
    assert confirmation.ROOT == trial.root == primary.ROOT / "confirmation"
    assert set(primary.ARCHIVES) < set(confirmation.ARCHIVES)
    assert trial.target == replay.TRIAL.target
    assert trial.arms == replay.TRIAL.arms
    with pytest.raises(ValueError, match="historical controls"):
        replay.check_decisions({"guard_regression": {"n": 1304}}, trial)
