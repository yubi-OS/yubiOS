"""Corroborate the independent panel without distributing the CLS inputs."""

import copy

import pytest
import q65_run
import q65c_confirm_panel as panel
import q65c_replay as replay
from q53_data import load, sha

TRIAL = q65_run.CONFIRM
ROOT = TRIAL.root


def test_same_arms_distinct_trial():
    assert TRIAL.arms == q65_run.Q65C.arms
    assert TRIAL.returns == q65_run.Q65C.returns
    assert TRIAL.narrow == q65_run.Q65C.narrow
    assert ROOT == panel.ROOT != q65_run.Q65C.root
    assert sha(ROOT / "fit.json") == sha(q65_run.Q65C.root / "fit.json")
    assert sha(ROOT / "seal.json") != sha(q65_run.Q65C.root / "seal.json")


def test_exhausted_payload_cannot_repeat_a_target():
    import random

    g = {
        "actor": "A",
        "recipient": "B",
        "item": panel.ITEMS[0],
        "count": panel.NUMBERS[0],
        "verb": next(iter(panel.PAST)),
        "negative": False,
    }
    prior = {panel.signature(dict(g, verb=v)) for v in panel.PAST}
    seen = prior.copy()
    quartet, other = panel._target(g, "A", "B", seen, random.Random(1))
    assert len(seen - prior) == 4
    assert {(f["actor"], f["negative"]) for f in quartet} == {
        ("A", False),
        ("A", True),
        ("B", False),
        ("B", True),
    }
    for f in quartet:
        assert f["verb"] not in (other, g["verb"])
        assert f["item"] == g["item"]
        assert f["count"] != g["count"]


def test_archive_lineage():
    inv = load(ROOT / "inventory.json")
    parent = ROOT.parent
    prior = load(parent / "inventory.json")
    assert inv["archive"] == {
        "previous.json": prior["panel"],
        "old-evidence.json": load(parent / "fingerprints.json")["inputs"][
            "old-evidence.json"
        ],
        "second.json": load(parent / "scope-lock.json")["challenge"],
        "third.json": load(parent / "evidence-lock.json")["challenge"],
    }
    assert inv["prose"] != prior["prose"]
    assert not inv["repeated_reports"] and not any(inv["overlap"].values())
    assert load(ROOT / "design.json")["reader"]["reader"] == "q65c-evidence"


def test_recompute_confirmation_and_reject_inverted_flags():
    result = replay.aggregate(TRIAL)
    assert result["paired"] == 158 and not result["numerical"]
    assert result["gates"] == load(ROOT / "gates.json")
    tables = load(ROOT / "results.json")
    for family in ("source", "preservation", "vector"):
        wrong = copy.deepcopy(tables)
        flag = next(iter(wrong[family]))
        wrong[family][flag] = not wrong[family][flag]
        with pytest.raises(ValueError, match="inconsistent gate"):
            replay.check_decisions(wrong)
