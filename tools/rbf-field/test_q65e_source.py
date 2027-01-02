"""Exercise scope, attribution and sign without any evaluation examples."""

import pytest
import q65e_source as source
from q64b_panel import accepted


@pytest.fixture(scope="module")
def model():
    return source.fit()


@pytest.mark.parametrize("action", ["gave", "did not give"])
@pytest.mark.parametrize(
    "proof",
    [
        "The original invoice proves that the tutor's account was accurate.",
        "The audit establishes the truth of the tutor's statement.",
        "I examined the files and confirmed the accuracy of the tutor's claim.",
        "We verified what the tutor told the teacher by checking the register.",
        "I compared the tutor's story against the ledger and found it accurate.",
        "I checked what the tutor said and found it to be true.",
        "The records disprove the tutor's statement.",
        "The signed records confirm that the tutor's statement is false.",
    ],
)
def test_bind_signed_proposition(model, action, proof):
    text = f"The tutor told the teacher that Zane {action} Luca 7 posters. {proof}"
    [m] = accepted(source.infer(model, text))
    assert m["frame"]["actor"] == "Zane" and m["frame"]["recipient"] == "Luca"
    refuted = "disprove" in proof or "is false" in proof
    assert m["frame"]["negative"] == ((action != "gave") != refuted)
    assert m["warrant"]["sign"] == (-1 if refuted else 1)
    assert not m["warrant"]["verified"]
    a, b = m["warrant"]["span"]
    assert text[a:b] == proof[:-1]


@pytest.mark.parametrize(
    "source_text",
    [
        'The tutor said, "Zane gave Luca 7 posters."',
        '"Zane gave Luca 7 posters," said the tutor.',
        "“Zane gave Luca 7 posters,” the tutor said.",
        "The tutor’s account was that Zane gave Luca 7 posters.",
        "An art tutor told me that Zane gave Luca 7 posters.",
    ],
)
def test_voice_and_offsets(model, source_text):
    proof = "The inspection records establish the truth of the tutor's testimony."
    text = source_text + " " + proof
    [m] = accepted(source.infer(model, text))
    a, b = m["span"]
    assert text[a:b] == "Zane gave Luca 7 posters"
    a, b = m["warrant"]["span"]
    assert text[a:b] == proof[:-1]


@pytest.mark.parametrize(
    "other",
    [
        "I verified my account.",
        "I verified the teacher's account.",
        "I confirmed the truth of the teacher's statement.",
        "I reviewed the documents and disproved the teacher's claim.",
        "I did not corroborate the tutor's assertion.",
        "The records only confirm when the tutor testified.",
        "The records confirm the date of the tutor's testimony.",
        "The evidence establishes that the tutor made a statement.",
        "The documents establish that the account was filed.",
        "The documents establish the origin of the tutor’s account.",
        "The records may verify the truth of the tutor's statement.",
        "I verified the tutor's account of the bus timetable.",
        "I proved the tutor's account was read to the class.",
        "I compared the timetable against the ledger and verified it was accurate.",
        "The evidence proves the teacher's report was false.",
        "The audit establishes the truth of the tutor's statement about lunch.",
        "I verified what the tutor told the doctor by checking the register.",
        "I checked the ledger.",
        "I confirmed the tutor's denial.",
    ],
)
def test_no_authorization(model, other):
    text = f"The tutor told the teacher that Zane gave Luca 7 posters. {other}"
    assert not accepted(source.infer(model, text))


@pytest.mark.parametrize(
    "prefix",
    [
        "The tutor never said that",
        "The tutor could have said that",
        "The tutor was told that",
        "The tutor denied that",
        "The tutor thought that perhaps",
        "The tutor and the pupil said that",
        "Suppose the tutor said that",
    ],
)
def test_no_new_support_from_an_unlicensed_source(model, prefix):
    text = f"{prefix} Zane gave Luca 7 posters. I confirmed the accuracy of the tutor's assertion."
    assert not accepted(source.infer(model, text))


def test_multiple_events_do_not_gain_new_support(model):
    text = (
        "The tutor said that Zane gave Luca 7 posters. "
        "A translator said that Kai sent Omar 4 maps. "
        "I confirmed the accuracy of the statement."
    )
    assert source.infer(model, text) == source.recovery.infer(model, text)


def test_direct_temporal_reading_unchanged(model):
    text = "On Monday, Zane did not give Luca 7 posters."
    assert source.infer(model, text) == source.recovery.infer(model, text)


@pytest.mark.parametrize(
    "prefix,proof",
    [
        (
            "The tutor told the judge that",
            "I confirmed the judge was telling the truth.",
        ),
        ("The tutor never said that", "I confirmed the tutor's statement."),
        ("The tutor was told that", "I confirmed the tutor's statement."),
        ("The tutor and the judge said that", "I confirmed the tutor's statement."),
        (
            "The judge's assistant told the tutor that",
            "I confirmed the tutor's statement.",
        ),
    ],
)
def test_old_warrant_cannot_override_explicit_conflicts(model, prefix, proof):
    text = f"{prefix} Zane gave Luca 7 posters. {proof}"
    assert not accepted(source.infer(model, text))
