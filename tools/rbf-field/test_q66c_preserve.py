"""Recount inherited Q65e direction and clean floors from affected rows."""

import numpy as np
import pytest
import q66c_preserve as audit
from q53_data import load, sha


def test_consistent_floor():
    assert audit.classify([-0.02, 0.1]) == "preserved"
    assert audit.classify([-0.03, -0.02]) == "unresolved"
    assert audit.classify([-0.1, -0.03]) == "failed"
    with pytest.raises(ValueError):
        audit.classify([0.2, 0.1])


@pytest.mark.parametrize("undated", [False, True])
def test_no_changes(undated):
    old = audit.screen([], undated, False)
    assert old["decisions"] == {"preserved": 16}
    assert all(
        row["lower_percentile_range"] == [row["registered"]] * 2
        for row in old["checks"].values()
    )


def test_bounds():
    draws = np.random.default_rng(50159).integers(16, size=(20000, 16))
    base = {"registry_counts": [[5, 5, 16]] * 16, "interval": [0, 0]}
    lost = np.full(16, -2)
    possible = np.full(16, 1)
    assert audit.limits(base, lost, possible, draws) == [-2 / 16, 1 / 16]
    with pytest.raises(ValueError):
        audit.limits(base, possible, lost, draws)


def test_undated_uniform():
    row = {
        "index": 12,
        "family": "agenda",
        "clean": False,
        "block": 1,
        "rejected": True,
        "changed": False,
    }
    key = "agenda_stock_direction"
    kept = audit.screen([row], True, False)["checks"][key]
    assert kept["changed"] == 0
    cut = audit.screen([row], True, True)["checks"][key]
    assert cut["lower_percentile_range"] == [
        cut["registered"] - 1 / 32,
        cut["registered"],
    ]


def test_published_bounds():
    report = load(audit.OUTPUT)
    for file in (
        audit.MODEL,
        audit.OUTPUT.parent / "event-fit.json",
        audit.OUTPUT.parent / "event.npz",
        audit.Q65E.root / "results.json",
        audit.Q65E.root / "undated.json",
    ):
        assert sha(file) == report["inputs"][file.name]
    assert audit.summary(report["raw"]) == report["results"]
    for item in report["results"].values():
        for result in item.values():
            assert len(result["checks"]) == 16
            assert (
                0 <= result["correct_count_retained"] <= result["count_before"] == 1627
            )


def test_eligibility_cost():
    report = load(audit.OUTPUT)
    for tag, pair, retained in (("primary", 1326, 1253), ("undated", 1367, 1294)):
        counts = report["raw"][tag]["routed_by_rule"]
        assert counts["no_filter"] == 1627
        assert counts["pair_99"] == pair
        assert counts["predicate_only"] == 1506
        assert counts["inventory"] == retained
        assert (
            retained == 1627 - report["results"][tag]["inventory_and_count"]["withheld"]
        )
        assert max(0, pair + 1506 - 1627) <= retained <= min(pair, 1506)
