"""Recompute the supplemental contrast independently of the private key store."""

import q65b_feedback
import q65b_replay
from q53_data import load
from q65b_panel import ROOT, inventory, prepare


def test_missing_feedback_is_never_a_failure_or_an_imputed_vote():
    counts = q65b_feedback.read("results")["counts"]
    for family in ("request", "agenda"):
        cohort = counts[family]
        assert cohort["all"]["n"] == 512
        assert 0 < cohort["cached"]["n"] == cohort["same_rows_zero"]["n"] < 512
    assert not counts["single"]["cached"]
    assert counts["single"]["all"]["n"] == 96


def test_public_recount_and_delivery_coverage(tmp_path):
    inventory(tmp_path)
    prepare(tmp_path)
    q65b_replay.public_feedback(tmp_path)
    delivery = q65b_feedback.read("delivery")
    v = delivery["all"]["vector"]
    assert v["both"] <= min(v["second"], v["passive"]) <= v["first"] < v["singles"]
    for cohort in ("request", "agenda", "single", "request_clean", "agenda_clean"):
        first = delivery["groups"][cohort]["vector"]
        totals = q65b_feedback.read("results")["counts"][cohort]
        assert first["first"] + first["route_failures"] == totals["cached"].get("n", 0)
    assert (
        load(ROOT / "scope-check.json")["panels"]["q65b"]["empty"]["false_before"] > 0
    )


def test_every_paired_comparison_can_be_rebuilt_from_dyad_totals():
    import pytest

    tree = load(ROOT / "results.json")["paired"]
    assert q65b_replay.verify_paired(tree) > 100
    tree["request"]["nine_stock"]["exact"]["two_sided"] = 0
    with pytest.raises(ValueError, match="paired"):
        q65b_replay.verify_paired(tree)
