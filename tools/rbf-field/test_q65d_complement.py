"""Independent examples for the opt-in, source-only complement parser."""

import pytest
import q65d_complement as reader
from q64b_panel import accepted

POS = "The intern says June sold Priya two books."
NEG = "The intern says June did not sell Priya two books."


@pytest.fixture(scope="module")
def model():
    return reader.fit()


@pytest.mark.parametrize(
    "followup",
    [
        "I have only verified that the intern was at work.",
        "I verified the report's date.",
        "The ledger confirms a story about a holiday.",
        "I witnessed the claim.",
        "I heard and verified that she made that claim.",
        "The signed ledger confirms only that the books were green.",
        "I refuted the suggestion that the books were new.",
        "I confirmed that this statement was made.",
        "I verified that this statement exists.",
        "The audit confirms that the intern was right about the weather.",
        "The audit disproves the claim concerning three books.",
        "The ledger confirms the sale to June.",
        "I saw the loan personally.",
        "The audit confirms the sale to Someone.",
        "I am hoping to verify this statement.",
        "I was told to verify the claim.",
        "I saw the intern say something and confirm this.",
        "I have not verified that claim.",
        "I can verify it if the ledger arrives.",
        "I confirmed that only one claim is true.",
        "I verified the claim but do not recall the seller.",
    ],
)
@pytest.mark.parametrize("lead", [POS, NEG])
def test_no_evidence_from_metadata_or_unrelated_target(model, lead, followup):
    trace = reader.infer(model, lead + " " + followup)
    assert not accepted(trace)
    assert trace[0]["frame"]["negative"] is (lead == NEG)
    assert "warrant" not in trace[0]


@pytest.mark.parametrize(
    "followup,sign",
    [
        ("I independently confirmed the entire report", 1),
        ("The original ledger disproves that statement", -1),
        ("We established that the claim was false", -1),
        ("I verified the truth of this account", 1),
        ("The signed audit verifies the claim concerning two books", 1),
        ("The records confirm that this account was accurate", 1),
    ],
)
@pytest.mark.parametrize("lead", [POS, NEG])
def test_signed_support_and_source_offsets(model, lead, followup, sign):
    text = lead + " " + followup + "."
    (m,) = accepted(reader.infer(model, text))
    assert m["frame"]["actor"] == "June"
    assert m["frame"]["recipient"] == "Priya"
    assert m["frame"]["negative"] is ((lead == NEG) != (sign < 0))
    assert m["warrant"]["verified"] is False
    assert m["warrant"]["sign"] == sign
    assert text[slice(*m["warrant"]["span"])] == followup


def test_denial_and_event_require_compatible_targets(model):
    assert not accepted(reader.infer(model, NEG + " I witnessed this sale."))
    assert not accepted(reader.infer(model, POS + " I confirmed that denial."))
    (m,) = accepted(reader.infer(model, NEG + " The audit refutes the denial."))
    assert m["frame"]["negative"] is False


def test_no_nearest_speaker_fallback(model):
    text = POS + " A visitor claims Ravi sold Tess four maps."
    assert not accepted(reader.infer(model, text + " I confirmed the sale."))
    (m,) = accepted(reader.infer(model, text + " I verified the sale by June."))
    assert m["frame"]["actor"] == "June"
    (m,) = accepted(reader.infer(model, text + " I verified the visitor's claim."))
    assert m["frame"]["actor"] == "Ravi"


def test_preserve_direct_assertion_and_scoped_restrictions(model):
    text = "Ravi handed in his forms. June sold Priya two books."
    assert len(accepted(reader.infer(model, text))) == 1
    restricted = (
        "The intern says June sold Priya at most two books. I confirmed this claim."
    )
    assert not accepted(reader.infer(model, restricted))
