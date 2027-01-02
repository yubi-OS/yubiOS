"""Offline Q65e preservation gates and a separate planted delivery failure."""

import json

import pytest
import q67_preservation as review


def test_reconstruct_all_sixteen_from_pinned_choices(tmp_path):
    data = review.saved()
    actual = review.recount(data, review.original(tmp_path))
    assert actual == json.loads((review.OUT / "preservation.json").read_bytes())
    assert actual["passes"] == 16
    assert len(data["entries"]) == 1632 and len(data["returns"]) == 1229
    for fam in ("request", "agenda"):
        for task, size in (("exact", 16), ("direction", 32)):
            tests = actual["tables"][fam][task]["preservation"]
            assert set(tests) == {"nine_stock", "stock", "q56", "refit"}
            for t in tests.values():
                assert t["n"] == 16 * size
                assert [z[2] for z in t["registry_counts"]] == [size] * 16
                assert t["passes"] and t["exact_passes"]
    for key, slots, delivered in (("q65e", 47183, 1451), ("guard_policy", 36703, 1450)):
        rows = [r[key] for r in actual["delivery"].values()]
        assert sum(r["first_slots"] for r in rows) == slots
        assert sum(r["faithful"] for r in rows) == delivered
        assert sum(r["unrouted"] for r in rows) == 5
    assert actual["delivery"]["agenda"]["guard_wide"]["passive"] == 457
    changed = actual["changed_indices"]
    assert [r["mode"] for r in changed] == ["wide", "policy"]
    assert {r["id"] for r in changed} == {"qe-agenda-14-2-0-0-neutral"}


def test_unchanged_evidence_and_failed_preservation_are_distinct():
    same = review.paired([(i, 1, 1) for i in range(16)], 1)
    assert same["interval"] == [0, 0] and same["passes"] and not same["pass_gain"]
    lost = review.paired([(i, 1, 0) for i in range(16)], 1)
    assert (
        lost["interval"] == [-1, -1] and not lost["passes"] and not lost["exact_passes"]
    )
    with pytest.raises(ValueError, match="incomplete block"):
        review.paired([(0, 1, 0)] * 16, 1)


def test_never_select_beyond_prefix_or_drop_unrouted_case():
    offers = list(range(29))
    controls = dict.fromkeys(["stock", "nine", "q56", "refit", "q65e"], 0)
    entry = {
        "gate": "retain",
        "cost": 9,
        "nine": 0,
        "policy": 0,
        "wide": 10,
        "nine_cosine_delta": [0] * 9,
        "wide_cosine_delta": [0] * 29,
    }
    assert review.inspect(controls, offers, controls, entry)["guard_policy"] == (0, 9)
    with pytest.raises(ValueError, match="unpaid"):
        review.inspect(controls, offers, controls, dict(entry, policy=10))
    with pytest.raises(ValueError, match="incorrect selective"):
        review.inspect(controls, offers, controls, dict(entry, cost=29))
    with pytest.raises(ValueError, match="unrouted"):
        review.inspect({}, [], {}, entry)
    assert review.inspect({}, [], {}, None)["guard_wide"] == (None, 0)
