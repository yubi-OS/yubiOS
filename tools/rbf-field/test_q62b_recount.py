"""Placement checks must detect edits even when aggregate accuracy is unchanged."""

from pathlib import Path

import pytest
from q53_data import load
from q62b_recount import _group

PANEL = (
    Path(__file__).resolve().parents[2]
    / "papers/data/rbf-field/q62/placement/panel.json"
)


def test_group_without_order():
    rows = load(PANEL)
    assert len(_group(rows[::-1])) == 512
    with pytest.raises(ValueError, match="duplicate"):
        _group([*rows, rows[0]])


def test_proposal_drift():
    rows = load(PANEL)
    rows[1]["text"] = rows[1]["text"].replace(
        "an earlier request", "the initial proposal"
    )
    with pytest.raises(ValueError, match="differs across positions"):
        _group(rows)


def test_denial_drift():
    rows = load(PANEL)
    rows[2]["noise"] = "yes"
    with pytest.raises(ValueError, match="wording or sign"):
        _group(rows)
    rows = load(PANEL)
    rows[4]["gold"]["negative"] = not rows[4]["gold"]["negative"]
    with pytest.raises(ValueError, match="target"):
        _group(rows)
