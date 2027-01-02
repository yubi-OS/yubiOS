"""Public recount tests for OMN-259 and the OMN-229 stop decision."""

import json
from collections import Counter

import pytest
import q67_qasrl as qa
import q67_review as review
from q67e_human import verify


def judgment(who, start):
    if start is None:
        return {"sourceId": who, "isValid": False}
    return {"sourceId": who, "isValid": True, "spans": [[start, start + 1]]}


def test_no_self_validation_and_no_double_vote():
    r = {
        "questionSources": ["A"],
        "answerJudgments": [judgment("C", 0), judgment("A", 1), judgment("B", None)],
    }
    assert [x["sourceId"] for x in qa.pair(r)] == ["B", "C"]
    assert qa.pair({**r, "answerJudgments": r["answerJudgments"][:2]}) is None
    assert (
        qa.pair({**r, "answerJudgments": [judgment("C", 0), judgment("C", 0)]}) is None
    )
    assert qa.compare(set(), set())["f1"] is None


def test_disputed_boundaries_remain_disputed():
    words = ["Red", "sails", "passed"]
    answers = {
        "questionSources": ["A"],
        "answerJudgments": [judgment("A", 0), judgment("C", 0), judgment("B", 1)],
    }
    stats = Counter()
    flags = []
    anchors = []
    result = qa.reference(
        {"questionLabels": {"test": answers}},
        "orig",
        qa.offsets(words),
        stats,
        flags,
        anchors,
    )
    assert not result and flags == [(1, 1)] and anchors == [(1, 1)]
    assert stats["shared_spans"] == 0 and stats["both_valid"] == 1
    with pytest.raises(ValueError, match="outside"):
        qa.spans(judgment("B", 3), qa.offsets(words))
    with pytest.raises(ValueError, match="validity"):
        qa.spans({"isValid": True}, qa.offsets(words))


def test_no_gold_borrowing_or_double_counting():
    r = {"sentenceTokens": ["form"]}
    g = {"sentenceTokens": ["forms"]}
    z = {("example", 0, "form"): {(0, 4)}}
    same = qa.overlap({"example": r}, {"example": r}, z, z)
    assert same["shared_seven_anchors"] == same["exact_span_overlap"]["common"] == 1
    changed = qa.overlap({"example": r}, {"example": g}, z, z)
    assert changed["shared_ids"] == 1 and changed["same_tokens"] == 0
    assert changed["exact_span_overlap"]["f1"] is None


def test_human_results_reconcile():
    data = json.loads((review.OUT / "qa.json").read_bytes())
    assert (
        data["distinct_inputs"] == 2663 and not data["shared_normalized_across_domains"]
    )
    paired = disputes = gold = 0
    for entry in data["domains"].values():
        a, b = entry["original"], entry["consolidated"]
        assert a["input"]["source_proposals"] == b["input"]["source_proposals"] == 0
        assert entry["overlap"]["same_tokens"] == b["input"]["sentences"]
        gold += b["input"]["sentences"]
        for group in ("all", "seven"):
            rec = a[group]
            v = rec["validity"]
            assert (
                qa.agreement(
                    [
                        (i, j)
                        for i in range(2)
                        for j in range(2)
                        for _ in range(v["table"][i][j])
                    ]
                )
                == v
            )
            assert rec["questions"] == v["pairs"] + rec.get("excluded_questions", 0)
            assert rec["both_valid"] == v["table"][1][1]
            assert rec["span_f1_both_valid"] == 2 * rec["shared_spans"] / (
                rec["first_spans"] + rec["second_spans"]
            )
        paired += a["all"]["validity"]["pairs"]
        disputes += a["all"]["validity"]["disagreements"]
    assert (paired, disputes, gold) == (14720, 1382, 999)


def test_controlled_decision_and_vocabulary():
    data = review.run()
    assert data == json.loads((review.OUT / "decision.json").read_bytes())
    assert data["human_looks_opened"] == 0 and list(
        data["strict_natural_f1"].values()
    ) == [None, None]
    assert data["default"] == "Q65e" and data["historical_preservation_passes"] == 16
    counts = data["counts"]
    for arm in ("bound", "guarded"):
        assert counts["source"][arm]["unsupported_targets"] == 48
        assert counts["source"][arm]["unsupported_report"] == 0
        for family in (
            "unfamiliar_names",
            "unfamiliar_predicate",
            "unfamiliar_item",
            "receipt",
        ):
            result = counts["family_" + family][arm]
            assert (
                result["targets"] == result["unsupported_targets"] == 12
                and result["sent"] == 0
            )
        assert (
            counts["state_absence"][arm]["sent"]
            == counts["state_missing"][arm]["sent"]
            == 0
        )
    assert counts["bare"]["guarded"]["unsupported_report"] == 13
    assert data["journal_control"]["verified_and_replayed"] == 384


def test_frozen_review_artifacts():
    verify(review.ROOT.parents[2], review.OUT / "SHA256SUMS")
