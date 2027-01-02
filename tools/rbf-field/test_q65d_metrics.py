"""Q65d metric invariants on synthetic records only."""

import json
from hashlib import sha256
from itertools import product

import pytest
import q65_diagnostics as diag
import q65_recount as audit
import q65_score as score
import q65c_mechanism as mechanism
from q65_run import Q65D


def _bank():
    rows = [
        {
            "actor": a,
            "recipient": b,
            "count": 3,
            "item": "keys",
            "verb": v,
            "negative": sign,
        }
        for (a, b), v, sign in product(
            [("Cleo", "Ravi"), ("Ravi", "Cleo")],
            ("send", "lend", "show", "give", "mail", "sell"),
            (True, False),
        )
    ]
    return rows + rows[:5]


def test_recount_uses_independent_order_and_validates_both_widths(tmp_path):
    assert Q65D.arms == audit.D_ARMS
    assert set(Q65D.narrow) == set(audit.D_NARROW)
    with pytest.raises(ValueError, match="one recount"):
        audit.recount(tmp_path, q65c=True, q65d=True)
    for arm in audit.D_ARMS:
        picks = [0] * len(audit.D_ARMS)
        picks[audit.D_ARMS.index(arm)] = 9 if arm in Q65D.narrow else 29
        with pytest.raises(ValueError, match=arm):
            audit._selected(list(range(29)), picks, _bank(), audit.D_ARMS)


def test_missing_from_nine_is_not_available_to_q65c_nine():
    offered = _bank()
    k = audit.digest("sample")
    entry = {"offered": offered, "frames": dict.fromkeys(Q65D.arms, offered[0])}
    row = {"facts": [offered[12]], "text": "sample", "branches": {"whole": [k]}}
    for arm in ("q65c_nine", "q65_nine", "nine", "stock"):
        metrics = score.whole(row, {k: entry}, arm)
        assert metrics["feedback"] == 9 and metrics["offered"] == 0
        assert diag.classify(row, {k: entry}, arm) == "unavailable"
    for arm in ("q65c", "q65d"):
        metrics = score.whole(row, {k: entry}, arm)
        assert metrics["feedback"] == 29 and metrics["offered"] == 1
        assert diag.classify(row, {k: entry}, arm) == "reversal"


def test_compare_senders_and_predicates_only_at_matched_width():
    gold = _bank()[0]
    frames = dict.fromkeys(Q65D.arms, gold)
    frames["q65c_nine"] = _bank()[12]
    frames["q65d"] = _bank()[2]
    row = {"facts": [gold], "branches": {"whole": ["sample"]}}
    result = mechanism._whole([row], {"sample": {"frames": frames}}, trial=Q65D)
    assert set(result["nine"]) == {"q65c_nine", "q65_nine", "stock"}
    assert set(result["q65d"]) == {"q65c", "q65", "q56"}
    assert result["nine"]["q65c_nine"]["direction"]["repairs"] == 1
    assert result["q65d"]["q65c"]["verb"]["losses"] == 1


def test_recount_keeps_empty_routes_in_narrow_and_wide_comparisons(tmp_path):
    rows, cuts = [], {}
    for family, block, form, flip, negative, view in product(
        audit.FAMILIES,
        range(16),
        range(4),
        (False, True),
        (False, True),
        ("clean", "neutral", "cue"),
    ):
        text = f"Sample {len(rows)}"
        rows.append(
            {
                "id": len(rows),
                "text": text,
                "facts": [dict(_bank()[0], negative=negative)],
                "type": family,
                "block": block,
                "form": form,
                "flip": flip,
                "view": view,
            }
        )
        cuts[audit.digest(text)] = {"old": [], "trace": [], "prior": []}
    blank = {key: [] for key in cuts}
    choices = {
        "arms": audit.D_ARMS,
        "picks": sha256(json.dumps(blank).encode()).hexdigest(),
    }
    for name, obj in {
        "panel": rows,
        "cuts": cuts,
        "captions": [],
        "menu": blank,
        "picks": blank,
        "choices": choices,
    }.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(obj))
    result = audit.recount(
        tmp_path, q65d=True, sizes=dict.fromkeys(audit.FAMILIES, 768)
    )
    for data in result["paired"].values():
        for control in ("nine_q65c", "nine_stock", "q65c"):
            assert data[control]["direction"]["n"] == 512
            assert data[control]["exact"]["two_sided"] == 1
        assert data["clean"]["nine"]["n"] == 256
