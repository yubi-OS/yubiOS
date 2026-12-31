"""Projection checks, including cases where existential matching hides an error."""

import json

import pytest
from q66b_metrics import FIELDS, RELAX, ROOT, counts, replay, total

F = {
    "actor": "Ada",
    "recipient": "Lou",
    "verb": "give",
    "count": 2,
    "item": "maps",
    "negative": False,
    "day": "2025-01-01",
}


def test_duplicate_cannot_fill_two_days():
    row = counts([F, dict(F, day="2025-01-02")], [F, F])
    assert row["matched"] == row["misses"] == row["extras"] == 1
    assert row["duplicates"] == row["duplicate_extras"] == 1
    assert row["mixed_docs"] == row["mixed_extras"] == row["loss_time"] == 1
    assert not row["exact"]
    valid = counts([F, F], [F, F])
    assert valid["exact"] == valid["duplicates"] == 1
    assert valid["duplicate_extras"] == valid["loss_time"] == 0


@pytest.mark.parametrize(
    "name,change",
    [
        ("sign", {"negative": True}),
        ("time", {"day": None}),
        ("time", {"day": "unknown"}),
        ("roles", {"actor": "Lou", "recipient": "Ada"}),
        ("verb", {"verb": "send"}),
        ("count", {"count": 3}),
        ("item", {"item": "cards"}),
    ],
)
def test_one_field_group_at_a_time(name, change):
    row = counts([F], [dict(F, **change)])
    assert row["extras_on_nonempty"] == row["loss_" + name] == 1
    assert sum(row["loss_" + k] for k in RELAX) == 1
    assert row["mixed_docs"] == row["false_empty"] == 0


def test_extra_with_correct_fact_does_not_reuse_target():
    row = counts([F], [F, dict(F, negative=True), dict(F, day=None)])
    assert row["mixed_docs"] == row["matched"] == 1
    assert row["mixed_extras"] == row["extras"] == 2
    assert row["loss_sign"] == row["loss_time"] == 0


def test_losses_are_not_a_partition():
    changed = dict(F, day=None, negative=True)
    row = counts([F], [changed])
    assert row["misses"] == 1 and not any(row["loss_" + k] for k in RELAX)
    row = counts([F, changed], [dict(F, day=None)])
    assert row["extras"] == row["loss_sign"] == row["loss_time"] == 1


def test_optional_strict_fields_stay_bound():
    f = dict(F, owner="Ada", span=[0, 3])
    changed = dict(f, actor="  ADA ", owner="Lou", span=[5, 8])
    assert counts([f], [changed])["exact"]
    for key in ("owner", "span"):
        fields = FIELDS + (key,)
        row = counts([f], [changed], fields=fields)
        assert not row["matched"] and not any(row["loss_" + k] for k in RELAX)
        with pytest.raises(KeyError):
            counts([f], [F], fields=fields)
    with pytest.raises(ValueError):
        counts([f], [changed], fields=FIELDS[:-1])


def test_document_boundaries_and_no_proposals():
    empty = counts([], [])
    assert empty["exact"] and total([empty])["f1"] is None
    score = total([counts([F], []), counts([], [F]), empty])
    assert score["documents"] == 3
    assert (
        score["exact"]
        == score["misses"]
        == score["extras"]
        == score["false_empty"]
        == 1
    )
    assert score["matched"] == score["mixed_docs"] == score["f1"] == 0


def test_replay_against_both_frozen_trials(tmp_path):
    result = replay(tmp_path)
    assert json.loads((tmp_path / "q66b-source.json").read_text()) == result
    previous = {
        "source": json.loads((ROOT / "source-results.json").read_text())["groups"],
        "followup": json.loads((ROOT / "followup.json").read_text()),
    }
    for trial, groups in result.items():
        for tag, arms in groups.items():
            for arm, row in arms.items():
                frozen = previous[trial][tag][arm]
                assert all(row[k] == v for k, v in frozen.items() if k in row)
                assert row["misses"] == row["gold"] - row["matched"]
                assert row["extras"] == row["proposals"] - row["matched"]
    assert result["source"]["controlled"]["returned"]["loss_sign"] == 11
    extra = result["followup"]["extra"]["revision"]
    assert extra["mixed_extras"] == 1 and extra["loss_time"] == 3
