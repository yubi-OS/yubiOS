"""Fresh authored clock checks preserve the blind sheet and targeted failures."""

from collections import Counter

from q53_data import load
from q66b_clock_holdout import OUTPUT, PANELS, ROOT, replay, scores


def test_clock_sheet_replays():
    result = replay()
    assert result == load(OUTPUT)
    for name, pairs in zip(PANELS, [24, 12], strict=True):
        rows = load(ROOT / (name + ".json"))
        assert len({r["id"] for r in rows}) == len(rows) == pairs * 2
        assert set(Counter(r["cluster"] for r in rows).values()) == {2}
        assert result[name]["pairs"] == pairs
    broad = result["clock-holdout"]
    assert broad["paired"]["changed_assertions"] == 0
    old = broad["totals"]["registered"]
    assert (old["strict_matches"], old["lemma_matches"]) == (0, 24)
    assert (old["explicit_deferrals_on_empty"], old["unrecovered_six_fields"]) == (
        8,
        16,
    )
    receipts = result["clock-holdout-receipts"]
    assert receipts["paired"] == {
        "match_gain": 11,
        "match_loss": 0,
        "changed_assertions": 15,
    }
    before, after = (receipts["totals"][name] for name in ("registered", "diagnostic"))
    assert (before["strict_matches"], after["strict_matches"]) == (7, 18)
    assert (before["strict_documents"], after["strict_documents"]) == (4, 8)
    assert (before["asserted_on_empty"], after["asserted_on_empty"]) == (4, 0)
    assert (after["unsupported_six_fields"], after["unrecovered_six_fields"]) == (1, 15)


def test_no_duplicate_credit_or_unknown_to_null():
    rows = load(ROOT / "clock-holdout-receipts.json")
    gold = next(row["expected"] for row in rows if row["id"] == "r04a")
    assert len(gold) == 2 and gold[0]["day"] == "unknown"
    duplicate = scores(gold, [gold[0]] * 2, False)
    assert duplicate["strict_matches"] == duplicate["unsupported_six_fields"] == 1
    assert duplicate["strict_documents"] == 0
    dropped = scores(gold, [{**gold[0], "day": None}, gold[1]], False)
    assert dropped["strict_matches"] == dropped["wrong_or_missing_day_given_six"] == 1
