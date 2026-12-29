"""Source-side tests for bounded evidence attachment, independent of vectors."""

import pytest
import q65d_source as reader
from q64b_panel import accepted


@pytest.fixture(scope="module")
def model():
    return reader.fit()


A = "The clerk says Ravi gave Cleo four keys."
B = "A visitor thinks Iris sold Tess two posters."
DENIAL = "The clerk says Ravi did not give Cleo four keys."


def frames(model, text):
    return [m["frame"] for m in accepted(reader.infer(model, text))]


@pytest.mark.parametrize(
    "tail",
    [
        "",
        "I did not see it.",
        "I cannot verify that.",
        "I heard they confirmed it.",
        "I saw the report myself.",
        "I verified the weather report.",
        "I witnessed that sale.",
        "I confirmed the transfer to Iris.",
        "I confirmed the transfer from Cleo.",
        "I confirmed three keys.",
        "I confirmed four stamps.",
        "I will verify that.",
        "I verified another transaction.",
        "I verified that?",
        "Someone else confirmed it.",
        "I confirmed nothing.",
        "I only checked the clerk's signature.",
    ],
)
def test_unresolved_or_mismatched(model, tail):
    assert not frames(model, A + " " + tail)


@pytest.mark.parametrize(
    "mention,tail,negative,sign",
    [
        (A, "I saw it myself", False, 1),
        (A, "The signed ledger confirms that transfer", False, 1),
        (DENIAL, "I personally verified this", True, 1),
        (A, "I explicitly deny that claim", True, -1),
    ],
)
def test_offsets_and_sign(model, mention, tail, negative, sign):
    text = mention + " " + tail + "."
    (m,) = accepted(reader.infer(model, text))
    assert m["frame"]["negative"] is negative
    assert m["frame"]["actor"] == "Ravi"
    assert text[slice(*m["span"])].startswith("Ravi")
    assert text[slice(*m["warrant"]["span"])] == tail
    assert m["warrant"]["sign"] == sign
    assert m["warrant"]["verified"] is False


@pytest.mark.parametrize(
    "mention",
    [
        "The clerk says Ravi might give Cleo four keys.",
        "The clerk says Ravi did not directly give Cleo four keys.",
        "The clerk says Ravi gave Cleo at most four keys.",
    ],
)
def test_do_not_discard_qualifications(model, mention):
    assert not frames(model, mention + " I verified this.")


@pytest.mark.parametrize(
    "target,actor",
    [
        ("first report", "Ravi"),
        ("second claim", "Iris"),
        ("sale", "Iris"),
        ("transfer to Cleo", "Ravi"),
        ("first transfer to Tess", None),
        ("report", None),
    ],
)
def test_unique_local_antecedent(model, target, actor):
    text = f"{A} {B} I verified the {target}."
    assert [f["actor"] for f in frames(model, text)] == ([actor] if actor else [])


def test_unrelated_assertion_remains(model):
    assert [f["actor"] for f in frames(model, A + " Iris sold Tess two posters.")] == [
        "Iris"
    ]


def test_unknown_pronoun_defers(model):
    assert not frames(model, A + " " + B + " I saw it myself.")


def test_original_offsets_after_normalization(model):
    text = "A visitor claims to remember Ravi giving Cleo four keys. I saw it myself."
    (m,) = accepted(reader.infer(model, text))
    assert "giving" in text[slice(*m["span"])]
    assert text[slice(*m["warrant"]["span"])] == "I saw it myself"


def test_coordinated_warrant(model):
    text = A[:-1] + ", but I witnessed the transfer myself."
    (m,) = accepted(reader.infer(model, text))
    assert text[slice(*m["warrant"]["span"])] == "I witnessed the transfer myself"


def test_fabrication_is_not_support(model):
    assert not frames(model, A + " I confirmed that the report was fabricated.")
