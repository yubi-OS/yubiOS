"""Independent tests at the boundary between vectors, text and inventory."""

import json

import pytest
import q64_ledger as ledger
from q59d_fixture import TEST, TRAIN
from q59d_reader import verify_proof

TEXT = "On Friday morning at South, Hugo gave exactly 5 keys to Tess."
FRAME = {
    "actor": "Hugo",
    "recipient": "Tess",
    "verb": "give",
    "count": 5,
    "item": "keys",
    "negative": False,
}


@pytest.mark.parametrize(
    "mutation",
    [
        {"actor": "Tess", "recipient": "Hugo"},
        {"verb": "mail"},
        {"count": 6},
        {"count": 5.0},
        {"item": "books"},
        {"negative": True},
        {"negative": 0},
        {"scope": "South"},
    ],
)
def test_require_all_fields_and_exact_types(mutation):
    out = ledger.review(TEXT, [FRAME | mutation])
    assert not out["verified"] and not out["matched"] and not out["source_match"]


def test_match_is_not_world_truth():
    for text in (
        TEXT,
        "Exactly 5 keys were given to Tess by Hugo on Friday morning at South.",
    ):
        out = ledger.review(text, [FRAME])
        assert out["matched"] and out["source_match"] and not out["verified"]
    partial = ledger.review(TEXT.replace(" at South", ""), [FRAME])
    assert partial["matched"] and not partial["source_match"]
    for text in (f'"{TEXT}"', "I'm told " + TEXT, TEXT + " Or did he?", "", TEXT * 100):
        assert not ledger.review(text, [FRAME])["matched"]
    assert ledger.review(TEXT, [])["partitions"] == []
    assert ledger.review(TEXT, [FRAME] * 3)["partitions"] == []


def test_identity_hints_cannot_authorize_exclusion():
    clauses = "Hugo gave 5 keys to Tess. Tess was given 5 keys by Hugo."
    for hint, label in (
        ("They describe one event.", "same"),
        ("Two separate events took place.", "distinct"),
        ("Two reports arrived.", "unknown"),
    ):
        out = ledger.review(f"{clauses} {hint}", [FRAME] * 2)
        assert out["identity"] == label
        assert out["partitions"] == ["00", "01"]
        assert not out["verified"] and not out["source_match"]


def test_controlled_journal_is_one_edit():
    for legacy in (TRAIN, TEST):
        assert not set(legacy[0]).intersection(ledger._NAMES)
        assert not set(legacy[2]).intersection(ledger._ITEMS)
    primary, facts, bounds = ledger._journal(3, 5, "actual")
    for mode in ledger.MODES[1:]:
        other, held, changed = ledger._journal(3, 5, mode)
        assert held == facts and changed == (False, bounds[1])
        assert primary["query"] == other["query"]
        a, b = primary["records"], other["records"]
        assert a.keys() == b.keys()
        assert all(a[i]["title"] == b[i]["title"] for i in a)
        assert sum(a[i]["body"] != b[i]["body"] for i in a) == 1


def test_empty_table_and_no_table_are_different():
    journal, _, _ = ledger._journal(2, 4, "actual")
    small = ledger.acquire(journal, budget=12)
    assert small["prediction"] == "defer" and small["support"] is None
    assert small["cost"] <= 12
    full = ledger.acquire(journal)
    assert full["prediction"] == "inconsistent" and full["support"] == {}
    assert verify_proof(journal, full)
    weakened, _, _ = ledger._journal(2, 4, "quote")
    assert ledger.acquire(weakened)["support"] == {"01": 2}
    assert not verify_proof(weakened, full)


def test_independent_enumeration_and_proof_repairs():
    report = ledger.benchmark()
    assert json.loads(json.dumps(report, allow_nan=False)) == report
    summary = report["ledger"]
    assert summary["negative_checks"] == 3 * summary["journals"] == 576
    assert summary["joint_changed"] > summary["verdict_changed"] > 0
    assert summary["invented_by_projection"] >= summary["coupled"] > 0
    for policy in report["policies"].values():
        assert 0 < policy["certified_at_62"] < policy["exact"] == 192
        assert policy["cost"] <= 192 * 102
    for panel in report["identity"].values():
        assert panel["total"] == 48
        assert (
            sum(
                panel[k]
                for k in ("correct_definite", "wrong_definite", "deferred_definite")
            )
            == 32
        )
