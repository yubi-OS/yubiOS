"""Post-hoc grading changes only the licensed noun inflections."""

import json

import pytest
from q66_grading_audit import RESULT, compare, replay, summarize

GOLD = {
    "actor": "Jo",
    "recipient": "Sam",
    "verb": "send",
    "count": 3,
    "item": "map",
    "negative": False,
    "day": "2024-02-29",
}
PLURAL = {**GOLD, "item": "maps"}


@pytest.mark.parametrize(
    "mutation",
    [
        {"recipient": "Samuel"},
        {"actor": "Sam", "recipient": "Jo"},
        {"verb": "show"},
        {"count": 4},
        {"item": "cards"},
        {"negative": True},
        {"day": None},
        {"day": "unknown"},
        {"day": "2024-02-28"},
    ],
)
def test_other_changes_are_still_errors(mutation):
    row = compare([GOLD], [{**PLURAL, **mutation}])
    assert row["normalized"] == row["strict"] == 0
    assert row["extras"] == row["misses"] == 1
    assert row["day_only"] == int("day" in mutation)


def test_item_normalization_is_conservative():
    assert compare([GOLD], [PLURAL])["inflection_only"] == 1
    assert PLURAL["item"] == "maps"
    for count in (0, 1, None):
        assert not compare([dict(GOLD, count=count)], [dict(PLURAL, count=count)])[
            "normalized"
        ]
    assert not compare([dict(GOLD, item="glas")], [dict(PLURAL, item="glass")])[
        "normalized"
    ]
    with pytest.raises(ValueError, match="asserted"):
        compare([GOLD], [dict(PLURAL, status="planned")])


def test_occurrences_cannot_be_reused_or_cross_documents():
    row = compare([GOLD], [GOLD, PLURAL])
    assert row["strict"] == row["normalized"] == row["extras"] == 1
    assert compare([GOLD, GOLD], [PLURAL])["misses"] == 1
    row = summarize({"a": [GOLD], "b": []}, {"a": [], "b": [PLURAL]})
    assert row["normalized"] == 0
    assert row["extras_on_empty"] == row["targets_without_output"] == 1
    with pytest.raises(ValueError, match="ID mismatch"):
        summarize({"a": [GOLD]}, {"b": [PLURAL]})


def test_binding_survives_coordinated_objects():
    other = dict(GOLD, item="box", recipient="Ren")
    assert (
        compare([GOLD, other], [dict(GOLD, item="boxes"), dict(other, item="maps")])[
            "normalized"
        ]
        == 0
    )


def test_public_recount():
    result = replay()
    assert result == json.loads(RESULT.read_bytes())
    scores = result["scores"]
    clock = scores["clock-holdout/registered"]
    assert (clock["strict"], clock["normalized"], clock["targets"]) == (0, 24, 40)
    assert clock["targets_without_output"] == clock["misses"] == 16
    assert all(
        s["inflection_only"] == 0
        for name, s in scores.items()
        if not name.startswith("clock-holdout/")
    )
    for arm in ("q66b", "q66c"):
        prose = scores[f"{arm}/prose"]
        assert prose["strict"] == prose["normalized"] == 0
        assert prose["day_only"] == prose["extras"] == 1
        assert prose["unmatched_even_without_day"] == 32
