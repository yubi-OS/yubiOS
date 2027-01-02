"""Controls for frozen lexical generation and readback in OMN-274."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import followup_lexical as study
import followup_lexical_stress as stress
import followup_lexical_support as support


@pytest.fixture(scope="module")
def cached():
    return study.inputs(study.BASE / "inputs")


@pytest.mark.parametrize("arm", ["weighted", "positive", "all"])
def test_pooled_generator_drops_position_and_duplicate_occurrences(cached, arm):
    bank, record = cached
    for text in study.observations():
        _, terms = bank[text]
        vocab = record["vocab"]
        result = study.candidates(terms, arm, vocab, {})
        assert study.candidates(terms[::-1] + terms, arm, vocab, {}) == result
        assert len(result) == 2
        first, reverse = result
        assert reverse == {
            **first,
            "actor": first["recipient"],
            "recipient": first["actor"],
        }


def test_no_evidence_and_unknown_policy():
    for mode in study.MODES:
        assert (
            study.candidates(
                [],
                mode,
                {
                    s: [i]
                    for i, s in enumerate({s for v in study.VOCAB.values() for s in v})
                },
                {},
            )
            == []
        )
    with pytest.raises(ValueError):
        study.candidates([], "invalid", {}, {})


def test_original_replay():
    totals = study.verify()["total"]
    for arm in ("weighted", "positive", "all"):
        v = totals[arm]
        assert (
            v["offered"],
            v["direct"],
            v["expanded_faithful"],
            v["closed_faithful"],
        ) == (224, 224, 224, 84)
        assert v["closed_missing"] == 3
    assert totals["ordered"]["direct"] == 142
    assert totals["full"]["direct"] == 224
    assert "closed_faithful" not in totals["typed"]


def test_challenge_replay():
    scores = stress.verify()
    for arm in ("weighted", "positive", "all"):
        for group, hits, pairs in (
            ("active", 32, 16),
            ("passive", 18, 7),
            ("recipient_first", 31, 15),
        ):
            x = scores[group][arm]
            assert x["offered"] == 32
            assert x["direct"] == x["expanded_faithful"] == hits
            assert x["complete_pairs"] == pairs
            assert x["direct_reversed"] == 32 - hits
        assert scores["total"][arm]["expanded_stable_wrong"] == 72
        for group in ("absent_name", "absent_verb"):
            assert scores[group][arm]["offered"] == 0
            assert scores[group]["typed"]["expanded_faithful"] == 32


def test_source_and_lexical_access_are_separate():
    bank, record = study.inputs(study.BASE / "challenge")
    for text, group, f in stress.panel():
        if group == "absent_name":
            assert f["actor"] not in study.VOCAB["names"]
        elif group == "absent_verb":
            assert f["verb"] not in study.VOCAB["positive"]
        else:
            continue
        assert study.clause(text) == f
        assert f not in study.candidates(bank[text][1], "weighted", record["vocab"], {})


def test_rejecting_partial_spellings_also_drops_correct_answers():
    data = support.compute()
    assert data == study.read(study.BASE / "support.json")
    assert data["original"]["summary"]["total"]["correct_held"] == 3
    v = data["stress"]["summary"]["total"]
    assert (v["held"], v["wrong_kept"], v["faithful"]) == (57, 15, 81)
    assert data["full_original"]["summary"]["total"]["faithful"] == 224
    assert data["full_stress"]["summary"]["total"]["held"] == 57
    assert data["full_stress"]["summary"]["total"]["wrong_kept"] == 15
