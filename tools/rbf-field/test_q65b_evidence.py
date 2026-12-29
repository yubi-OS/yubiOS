"""Use no feedback to reject a premise. Keep the original Q65b variant intact."""

import pytest
import q65_events
import q65b_source
from q64b_panel import accepted
from q65b_evidence import infer


@pytest.fixture(scope="module")
def model():
    return q65b_source.fit()


@pytest.mark.parametrize(
    "claim", ["David gave Zane six keys", "David did not give Zane six keys"]
)
def test_no_inference_from_lack_of_evidence(model, claim):
    text = f"There is insufficient evidence that {claim}."
    guarded = infer(model, text)
    assert not accepted(guarded)
    assert guarded[0]["frame"]["negative"] == ("did not" in claim)
    if accepted(q65b_source.infer(model, text)):
        a, b = guarded[0]["limitation"]["span"]
        assert guarded[0]["limitation"]["text"] == text[a:b]
        assert not guarded[0]["limitation"]["verified"]
    result = q65_events.decode(text, model, None, object(), evidence=True)
    assert result["events"] == [] and not result["evidence"]["verified"]


def test_evidence_veto_keeps_separate_facts(model):
    base = "David gave Zane six keys."
    for prefix in (
        "There is sufficient evidence that ",
        "A different file contains insufficient evidence. ",
        "",
    ):
        text = prefix + base
        assert infer(model, text) == q65b_source.infer(model, text)
        assert len(accepted(infer(model, text))) == 1


def test_veto_cannot_be_combined_with_competing_scope_modes(model):
    with pytest.raises(ValueError, match="one"):
        q65_events.decode("Empty.", model, None, object(), q65b=True, evidence=True)
