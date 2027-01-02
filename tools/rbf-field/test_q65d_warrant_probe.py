"""The witness, rather than a merely mentioned participant, must match."""

import pytest
import q65d_warrant_probe as probe
from q64b_panel import accepted


@pytest.fixture(scope="module")
def model():
    return probe.prior.fit()


@pytest.mark.parametrize("action", ["gave", "did not give"])
@pytest.mark.parametrize(
    "proof",
    [
        "The records confirm the truth of the clerk's testimony.",
        "I verified the clerk's account by checking the ledger.",
        "We verified that the clerk's statement is accurate by examining the receipts.",
    ],
)
def test_signed_endorsement(model, action, proof):
    text = f"The clerk told the judge that Aria {action} Hugo 3 letters. {proof}"
    [m] = accepted(probe.infer(model, text))
    assert m["frame"]["negative"] is (action != "gave")
    a, b = m["warrant"]["span"]
    assert text[a:b] == proof[:-1] and not m["warrant"]["verified"]


@pytest.mark.parametrize(
    "proof",
    [
        "The records confirm the truth of the judge's testimony.",
        "I verified the judge's account by checking the ledger.",
        "I verified the dentist's statement by checking the ledger.",
        "I verified the clerk's signature by checking the ledger.",
        "The records confirm that the clerk made a statement.",
        "I did not verify the clerk's account by checking the ledger.",
        "I verified the clerk's statement about rent.",
        "I refuted the judge's account.",
        "I plan to verify the clerk's account.",
        "The transcript confirms the date of the clerk's testimony.",
        "The audit confirms the truth of a different statement.",
    ],
)
def test_unrelated_or_unsettled(model, proof):
    text = f"The clerk told the judge that Aria gave Hugo 3 letters. {proof}"
    assert not accepted(probe.infer(model, text))


def test_multiple_antecedents_do_not_license_new_support(model):
    text = (
        "The clerk said that Aria gave Hugo 3 letters. "
        "A driver claimed that Tess sold Omar 5 maps. "
        "I verified the statement by checking the ledger."
    )
    assert not accepted(probe.infer(model, text))


def test_unrelated_primary_sentence_is_unchanged(model):
    text = "Aria gave Hugo 3 letters."
    assert probe.infer(model, text) == probe.prior.infer(model, text)


@pytest.mark.parametrize(
    "prefix, proof",
    [
        ("the clerk said that", "i verified my account by checking the register"),
        ("the clerk never said that", "the records confirm the truth of the statement"),
        (
            "the clerk might have said that",
            "i verified the statement by checking the log",
        ),
    ],
)
def test_owner_and_antecedent_must_be_licensed(prefix, proof):
    assert not probe._bound(prefix, proof)
