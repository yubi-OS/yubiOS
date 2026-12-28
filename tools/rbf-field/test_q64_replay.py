"""Independent arithmetic checks of the archived outcomes."""

import pytest
from q53_data import load
from q64_edit import edit
from q64_panel import ROOT
from q64_recount import recount


@pytest.mark.parametrize("sign", ["", "not "])
@pytest.mark.parametrize("first", [True, False])
def test_context_edit_leaves_negation_alone(sign, first):
    target = "Tess did not lend 5 posters to Nora."
    background = "The motion " + sign + "to sell the posters never came to a vote."
    t = " ".join([background, target] if first else [target, background])
    new, crop = edit(t)
    assert crop == target
    assert new.replace(" almost ", " never ") == t
    assert new.count("not") == t.count("not")
    with pytest.raises(ValueError):
        edit(new)
    with pytest.raises(ValueError):
        edit(t + " " + background)


def test_recount_cached_evidence():
    assert recount(ROOT) == load(ROOT / "recount.json")


def test_gates_and_gain_accounting():
    s = load(ROOT / "results.json")
    d = load(ROOT / "diagnostics.json")
    assert not s["primary_pass"]
    for panel in ("dispatch", "minutes"):
        c = s["contrasts"][panel]["q56"]["exact"]
        counts = d["groups"][panel]["totals"]
        assert c["repairs"] - c["losses"] == c["gain"]
        assert c["gain"] == sum(
            counts[k] for k in ("role_term", "verb_term", "interaction")
        )
        assert (
            sum(counts.get(k, 0) for k in ("absent", "missed", "non_event"))
            + s["summary"][panel]["whole"]["q64"]["exact"]
            == 512
        )


def test_preserved_errors_are_not_repairs():
    receipt = load(ROOT / "delivery.json")
    for group in receipt["roundtrip"].values():
        for arm in group.values():
            if arm.get("emitted"):
                assert (
                    arm["direction"] - arm["g5_losses"] + arm["g5_repairs"]
                    == arm["g5_direction"]
                )
                assert (
                    arm["blind_wrong_retained"]
                    <= arm["emitted"] - arm["selected_exact"]
                )


def test_prose_count_is_not_pooled_with_templates():
    s = load(ROOT / "results.json")["summary"]
    for path, arms in s["authored"].items():
        for model, c in arms.items():
            for metric in ("n", "exact", "feedback", "queries", "false_alarm"):
                assert c[metric] == sum(
                    s[tag][path][model][metric]
                    for tag in ("empty", "single", "dual", "open")
                )


def test_identity_and_truth_are_joint():
    r = load(ROOT / "ledger.json")
    assert r["ledger"]["invented_by_projection"] > 0
    assert r["ledger"]["joint_changed"] >= r["ledger"]["verdict_changed"]
    assert all(p["exact"] == r["ledger"]["journals"] for p in r["policies"].values())
