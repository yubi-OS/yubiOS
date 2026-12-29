"""Positive and negative scope, veto monotonicity and frozen public checks."""

from copy import deepcopy

import pytest
import q65_events
import q65c_commitment
import q65c_evidence
import q65c_replay
from q53_data import load
from q64b_panel import accepted
from q65_run import Q65C
from q65c_scope_run import trace


@pytest.fixture(scope="module")
def model():
    return q65c_evidence.fit()


@pytest.mark.parametrize(
    "clause", ["Ravi gave Cleo four keys", "Ravi did not give Cleo four keys"]
)
@pytest.mark.parametrize(
    "context",
    [
        "People are saying that {}.",
        "In the unlikely event that {}, call back.",
        "Evidence that {} has yet to emerge.",
        "Officials have yet to prove that {}.",
        "It looks as though {}, but we can't be sure.",
        "People are saying that the inspectors found that {}.",
    ],
)
def test_no_assertion_or_lookup(model, clause, context):
    text = context.format(clause)
    before, after = trace(model, text, revised=True)
    assert before and not accepted(after)
    for m in after:
        if "limitation" in m:
            a, b = m["limitation"]["span"]
            assert m["limitation"]["text"] == text[a:b]
            assert m["limitation"]["verified"] is False
    result = q65_events.decode(text, model, None, {}, evidence_scope=True)
    assert result["events"] == [] and not result["verified"]


@pytest.mark.parametrize(
    "lead", ["We found that ", "It turned out that ", "The audit established that ", ""]
)
@pytest.mark.parametrize("negative", [True, False])
def test_polarity_survives_embedded_transfer(model, lead, negative):
    sentence = (
        lead + "Ravi " + ("did not give" if negative else "gave") + " Cleo four keys."
    )
    before, after = trace(model, sentence, revised=True)
    assert len(accepted(after)) == 1
    assert accepted(before) == accepted(after)
    assert accepted(after)[0]["frame"]["negative"] is negative


def test_scope_variants_exclusive(model):
    for flag in ("q65b", "q65c", "evidence", "guarded", "qualified", "commitment"):
        with pytest.raises(ValueError, match="one Q65"):
            q65_events.decode(
                "Example.", model, None, {}, evidence_scope=True, **{flag: True}
            )


def test_evidence_operator_precedence():
    assert not q65c_evidence.veto("we found that ravi did not", "the keys to cleo")
    assert q65c_evidence.veto("we never found that ravi", "the keys to cleo")
    assert q65c_evidence.veto(
        "people are saying that we found that ravi", "the keys to cleo"
    )
    assert q65c_commitment.veto("we found that ravi", "the keys to cleo")


def test_registered_gate_is_falsifiable():
    r = load(Q65C.root / "results.json")
    q65c_replay.check_decisions(r)
    for gate in ("vector", "preservation", "source"):
        changed = deepcopy(r)
        k = next(iter(changed[gate]))
        changed[gate][k] = not changed[gate][k]
        with pytest.raises(ValueError, match="inconsistent gate"):
            q65c_replay.check_decisions(changed)
