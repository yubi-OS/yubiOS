"""Keep Q65b and original Q65 protocols distinct across replay paths."""

from itertools import product

import pytest
import q65_recount
import q65_run
import q65_score
from q53_data import load, save
from q55_freeze import digest
from q65b_panel import ROOT, SIZES


def test_locked_trials_keep_independent_arm_orders_and_widths():
    trial = q65_run.Q65B
    assert trial.arms == q65_recount.B_ARMS
    assert q65_run.DEFAULT.arms == q65_recount.ARMS
    assert set(trial.narrow) == {"stock", "nine", "q65_nine"}
    assert q65_run.archive("picks.json", trial=trial) == ROOT / "picks.json"
    with pytest.raises(ValueError, match="guarded"):
        q65_run.archive("picks.json", True, trial=trial)
    menus = [
        {
            "actor": a,
            "recipient": b,
            "verb": v,
            "negative": n,
            "item": "coins",
            "count": 5,
        }
        for (a, b), v, n in product(
            [("Aria", "Zane"), ("Zane", "Aria")], range(6), (False, True)
        )
    ]
    bank = menus + menus[:5]
    choices = [8 if arm in trial.narrow else 28 for arm in trial.arms]
    q65_recount._selected(list(range(29)), choices, bank, trial.arms)
    for a in trial.narrow:
        bad = choices.copy()
        bad[trial.arms.index(a)] = 9
        with pytest.raises(ValueError, match=a):
            q65_recount._selected(list(range(29)), bad, bank, trial.arms)


def test_panel_stream_refuses_permuted_inputs_before_opening_vectors(tmp_path):
    (tmp_path / "inventory.json").write_bytes((ROOT / "inventory.json").read_bytes())
    save(tmp_path / "source0.json", ["arbitrary"])
    with pytest.raises(ValueError, match="source order"):
        q65_run.panel_stream(tmp_path)


def test_coverage_and_prespecified_partitions():
    rows = load(ROOT / "panel.json")
    assert len(rows) == sum(SIZES.values()) == 1960
    groups = dict(q65_score.groups(rows, trial=q65_run.Q65B))
    for a, b, expected in (
        ("single_clean", "single_competition", (48, 48)),
        ("new_dyads", "reused_dyads", (256, 768)),
    ):
        assert (len(groups[a]), len(groups[b])) == expected
        assert not {r["id"] for r in groups[a]} & {r["id"] for r in groups[b]}
    assert len(groups["authored"]) == 160
    assert len(groups["unseen_facts"]) == 112


def test_narrow_prior_cannot_claim_coverage_from_wide_menu():
    r = {
        "text": "report",
        "facts": [
            {
                "actor": "a",
                "recipient": "b",
                "count": 5,
                "item": "coins",
                "negative": False,
                "verb": "show",
            }
        ],
    }
    k = digest(r["text"])
    r["branches"] = {"whole": [k]}
    entry = {
        "offered": [{}] * 9 + r["facts"],
        "frames": {key: {} for key in ("nine", "q65_nine", "stock", "q65b")},
    }
    for arm in ("stock", "nine", "q65_nine"):
        assert q65_score.whole(r, {k: entry}, arm)["offered"] == 0
    assert q65_score.whole(r, {k: entry}, "q65b")["offered"] == 1
