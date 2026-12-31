"""Corpus integrity, end-to-end replay and one-to-one date scoring."""

import pytest
from q53_data import load
from q66b_prose import ARMS, RESULT, ROOT, metrics, replay, score


def test_both_passes_and_adjudication_cover_exactly_these_documents():
    rows = {r["id"]: r["text"] for r in load(ROOT / "prose.json")}
    a, b, final = [
        load(ROOT / ("prose-" + s + ".json")) for s in ("gold", "b", "final")
    ]
    assert len(rows) == 40
    assert {key for key in rows if a[key] != b[key]} == {
        "pg13617-234",
        "pg3199-254",
        "pg3199-270",
        "pg3199-364",
    }
    for labels in (a, b, final):
        assert labels.keys() == rows.keys()
        for key, events in labels.items():
            for e in events:
                lo, hi = e["span"]
                assert 0 <= lo < hi <= len(rows[key])
                assert rows[key][lo:hi].isalpha()
    assert (
        sum(e["status"] == "asserted" for events in final.values() for e in events)
        == 33
    )


def test_day_and_positive_coverage_do_not_imply_strict_recovery():
    gold = load(ROOT / "prose-final.json")["pg11314-243"][0]
    wrong = dict(gold, day="1796-03-09")
    stats = metrics([gold], [wrong], "asserted")
    assert (
        stats["positive_covered"] == stats["dated_covered"] == stats["loss_time"] == 1
    )
    assert stats["dated_matched"] == stats["positive_exact"] == 0
    repeated = metrics([gold], [gold, gold], "asserted")
    assert repeated["dated_matched"] == repeated["duplicate_extras"] == 1
    assert not repeated["positive_exact"]
    assert not metrics([], [], "deferred")["exact"]
    assert not metrics([], [], "asserted", lost=1)["exact"]


def test_missing_records_cannot_count_as_abstentions():
    with pytest.raises(ValueError, match="document ID mismatch"):
        score([{"id": "missing"}], {}, {"missing": []})


def test_full_public_replay():
    result = replay()
    assert result == load(ROOT / RESULT)
    for group, actual in result["groups"].items():
        assert set(actual) == set(ARMS)
        expected = {"presidents": (22, 19, 11), "clemens": (11, 7, 3)}[group]
        for trial in actual.values():
            for row in trial.values():
                assert row["documents"] == 20
                assert (
                    row["gold"],
                    row["positive_docs"],
                    row["dated_gold"],
                ) == expected
                assert row["matched"] + row["misses"] == row["gold"]
                assert row["matched"] + row["extras"] == row["proposals"]
