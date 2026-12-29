"""Scope regressions. No future panels or embedding access."""

import pytest
import q65c_source as reader
from q64b_panel import accepted


@pytest.fixture(scope="module")
def model():
    return reader.fit()


@pytest.mark.parametrize(
    "statement", ["Milo sold Nora five maps", "Milo did not sell Nora five maps"]
)
@pytest.mark.parametrize(
    "template",
    [
        "Evidence that {} is missing.",
        "That {} remains unsubstantiated.",
        "The review stopped short of concluding that {}.",
        "The audit did not establish that {}.",
        "The file does not show that {}.",
        "The log does not prove beyond doubt that {}.",
        "There is zero proof that {}.",
        "That {} rests on speculation.",
        "The statement that {} was retracted.",
        "The only witness testified that {}.",
        "According to a source, {}.",
        "{}, or so they said.",
        "We have a 70% chance that {}.",
        "It is not the case that {}.",
    ],
)
def test_no_commitment(model, statement, template):
    text = template.format(statement)
    trace = reader.infer(model, text)
    assert trace and not accepted(trace)
    for m in trace:
        if "limitation" in m:
            guard = m["limitation"]
            assert not guard["verified"]
            assert text[slice(*guard["span"])] == guard["text"]


@pytest.mark.parametrize(
    "text",
    [
        "Milo was required to sell Nora five maps.",
        "Milo agreed to sell Nora five maps.",
        "Milo did not sell Nora five maps by the deadline.",
        "Milo did not sell Nora five maps in public.",
        "Milo never personally sold Nora five maps.",
        "Was Milo obliged to sell Nora five maps?",
    ],
)
def test_no_unrestricted_fact(model, text):
    assert not accepted(reader.infer(model, text))


@pytest.mark.parametrize(
    "prefix",
    [
        "The video leaves no doubt that ",
        "No one disputes that ",
        "The records establish beyond dispute that ",
        "According to the dispatch ledger, ",
        "A second file is missing. ",
        "",
    ],
)
def test_polarity_preserved(model, prefix):
    for event, negative in [
        ("Milo sold Nora five maps", False),
        ("Milo did not sell Nora five maps", True),
    ]:
        text = prefix + event + "."
        (m,) = accepted(reader.infer(model, text))
        assert m["frame"] == {
            "actor": "Milo",
            "recipient": "Nora",
            "verb": "sell",
            "count": 5,
            "item": "maps",
            "negative": negative,
        }
        assert text[slice(*m["span"])] == event


def test_coordination_and_reset(model):
    text = (
        "The review stopped short of finding that Milo sold Nora five maps "
        "and Tess gave Aria six books. Iris lent Zane ten stamps."
    )
    trace = reader.infer(model, text)
    assert [m["scope"] for m in trace] == ["defer", "defer", "asserted"]
    assert reader.receipt(model)["reader"] == "q65c-source"


def test_qualified_cue_survives_normalization(model):
    text = "No one disputes that Milo did not sell Nora five maps in public."
    (m,) = reader.infer(model, text)
    guard = m["limitation"]
    assert m["scope"] == "defer" and guard["kind"] == "qualified"
    assert guard["text"] == text[:-1]


@pytest.mark.parametrize("text", ["", "  ", None, "a" * 4097])
def test_bad_input(model, text):
    with pytest.raises(ValueError):
        reader.infer(model, text)
