"""Independent scope controls using only the frozen vocabulary."""

import pytest

import q64b_panel
import q65b_source as reader


@pytest.fixture(scope="module")
def model():
    return reader.fit()


@pytest.mark.parametrize(
    "text",
    [
        "There is a 40% chance Iris gave David four cards.",
        "It is only rumored that Iris gave David four cards.",
        "Iris gave David four cards, or so we suspect.",
        "The odds are that Iris gave David four cards.",
        "Iris gave David four cards, though this is unverified.",
        "It is a slim chance Iris gave David four cards.",
        "Iris gave David four cards, with 80% confidence.",
        "For the avoidance of doubt, Iris might have given David four cards.",
    ],
)
def test_uncertainty(model, text):
    trace = reader.infer(model, text)
    assert trace and not q64b_panel.accepted(trace)


@pytest.mark.parametrize(
    "text,negative",
    [
        ("Never did Iris give David four cards.", True),
        ("For the avoidance of doubt, Iris did not give David four cards.", True),
        ("It was David that Iris gave four cards to.", False),
        ("Iris did not give David four cards, even though David was present.", True),
        (
            "Iris gave David four cards on the understanding that they would stay here.",
            False,
        ),
    ],
)
def test_direct(model, text, negative):
    (m,) = q64b_panel.accepted(reader.infer(model, text))
    assert m["frame"] == {
        "actor": "Iris",
        "recipient": "David",
        "verb": "give",
        "item": "cards",
        "count": 4,
        "negative": negative,
    }
    span = text[slice(*m["span"])]
    assert all(w in span for w in ("Iris", "David", "four cards"))
    assert not negative or ("not" in span or "Never" in span)


def test_limit_keeps_original_text_and_does_not_propagate(model):
    text = "For the avoidance of doubt, Iris did not directly send David four cards. June sold Hugo six coins."
    first, second = reader.infer(model, text)
    limit = first["limitation"]
    assert limit["kind"] == "qualified" and not limit["verified"]
    assert text[slice(*limit["span"])] == limit["text"] == text.split(".")[0]
    assert q64b_panel.accepted([first, second]) == [second]


def test_receipt(model):
    assert reader.receipt(model)["reader"] == "q65b-source"
