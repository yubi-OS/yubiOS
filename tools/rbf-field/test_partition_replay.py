"""The full run may refuse a report, but it may never drop the report."""

import pytest
from partition_panel import ROOT, build, contributors
from partition_replay import measure
from ssm_partitions import read


def test_registered_source_exposure():
    for k, v in build().items():
        assert v == read(ROOT / (k + ".json"))
    assert contributors() == read(ROOT / "contributors.json")
    shared = read(ROOT / "exposure.json")["known_primary_union"]["preservation"]
    assert shared["texts"] == shared["facts"] == 0
    assert (shared["names"], shared["dyads"], shared["verbs"]) == (16, 8, 3)


def test_complete_recount():
    results = measure(read(ROOT / "choices.json"))
    assert results == read(ROOT / "scores.json")
    for name, arm in results["preservation"].items():
        r = arm["returned"]
        assert (r["rows"], r["correct"], r["unsupported"]) == (48, 30, 16)
        assert r["by_support"]["supported"]["failed"] == 2
        assert r["abstained"] == (16 if name == "inventory" else 0)
        assert not arm["broken"] and not arm["repairs"]
        for split, n in (("test", 2), ("replication", 1)):
            case = results[split][name]["returned"]
            assert case["abstained"] == case["unsupported"] == case["rows"] == n


@pytest.mark.parametrize(
    "change",
    ["cost", "menu", "order", "inputs", "offset", "drop", "inventory", "return"],
)
def test_reject_drift(change):
    data = read(ROOT / "choices.json")
    k, row = next(
        (k, r)
        for k, r in data["rows"].items()
        if r["default"] and r["gate"]["count"] != r["gate"]["count_cost2"]
    )
    if change == "cost":
        row["gate"]["count"] = row["gate"]["count_cost2"]
    elif change == "menu":
        row["screened"]["options"].reverse()
    elif change == "order":
        data["lock"] = "stale"
    elif change == "inputs":
        data["inputs"].pop("queries.f32")
    elif change == "offset":
        row["screened"]["offsets"][row["screened"]["index"]] = 1
    elif change == "drop":
        data["rows"].pop(k)
    elif change == "inventory":
        row["accepted"] = not row["accepted"]
    else:
        data["return"].popitem()
    with pytest.raises(ValueError):
        measure(data)
