"""Scoped positive recoveries, safety, and evidence binding tests."""

import pytest
import q65d_recovery as reader
from q64b_panel import accepted


@pytest.fixture(scope="module")
def model():
    return reader.fit()


def events(model, text):
    return accepted(reader.infer(model, text))


@pytest.mark.parametrize(
    "text",
    [
        "That morning, Ravi did not give Cleo four books.",
        "On Tuesday, Ravi did not give Cleo four books.",
        "During the auction Ravi did not give Cleo four books.",
        "Ravi did not give Cleo four books before the weekend began.",
        "To Cleo, Ravi did not give four books on Thursday.",
        "The official ledger also shows that Ravi did not give Cleo four books.",
        "The inspection revealed that Ravi did not give Cleo four books.",
        "We know from the paperwork that Ravi did not give Cleo four books.",
    ],
)
def test_binding_and_scoped_denial(model, text):
    (m,) = events(model, text)
    assert m["frame"]["actor"] == "Ravi" and m["frame"]["negative"]
    if "context" in m:
        assert m["context"]["verified"] is False
        assert m["context"]["source_local"]
        assert text[slice(*m["context"]["span"])] == text.rstrip(".")


def test_specific_time_does_not_become_unrestricted(model):
    text = "Ravi did not give Cleo four books on Saturday."
    (m,) = events(model, text)
    assert m["context"]["kind"] == "temporal"
    assert "on Saturday" in text[slice(*m["context"]["span"])]


def test_quantified_denial_keeps_scope(model):
    text = "None of the four books were sent by Ravi to Cleo."
    (m,) = events(model, text)
    assert m["frame"]["negative"]
    assert m["context"]["kind"] == "quantified-denial"


def test_coordination_keeps_two_bindings_and_polarities(model):
    text = "The ledger confirms that Ravi gave Cleo four books and that Iris did not send Omar five maps."
    a, b = events(model, text)
    assert a["frame"]["actor"] == "Ravi" and not a["frame"]["negative"]
    assert b["frame"]["actor"] == "Iris" and b["frame"]["negative"]


@pytest.mark.parametrize(
    "text",
    [
        "That morning the clerk thought that Ravi gave Cleo four books.",
        "The register does not show that Ravi gave Cleo four books.",
        "The ledger cannot confirm that Ravi gave Cleo four books.",
        "It is unclear that Ravi gave Cleo four books.",
        "Ravi did not directly give Cleo four books on Monday.",
        "Did the ledger also confirm that Ravi gave Cleo four books?",
        "While waiting for confirmation, the clerk claimed Ravi gave Cleo four books.",
        "The clerk claimed Ravi gave Cleo four books and that Iris did not send Omar five maps.",
    ],
)
def test_scope_veto(model, text):
    assert events(model, text) == []


@pytest.mark.parametrize(
    "evidence",
    [
        "An independent witness corroborates this account in full.",
        "The full recording confirms the porter's statement.",
        "A separate investigation established the truth of the porter's claim.",
        "I know from direct observation that this is true.",
        "Another eyewitness independently confirmed the statement.",
    ],
)
def test_extra_evidence_must_preserve_a_denial(model, evidence):
    (m,) = events(
        model, "The porter claimed that Ravi did not give Cleo four books. " + evidence
    )
    assert m["frame"]["negative"]
    assert m["warrant"]["verified"] is False


@pytest.mark.parametrize(
    "evidence",
    [
        "The investigator confirmed the spelling of the porter's name.",
        "The inspection confirmed the report was filed.",
        "The official records prove that the porter made the claim.",
        "An independent witness verified another claim.",
        "The full records establish the truth of the clerk's statement.",
        "A second source said the statement was true.",
        "Our own investigation did not corroborate the porter's story.",
    ],
)
def test_recognition_of_a_speaker_does_not_validate_content(model, evidence):
    assert not events(
        model, "The porter claimed Ravi gave Cleo four books. " + evidence
    )
