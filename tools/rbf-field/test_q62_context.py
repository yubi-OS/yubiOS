"""Source reader tests. Do not read evaluation labels or vectors."""

import pytest
import q62_context as c


@pytest.fixture(scope="module")
def model():
    return c.fit()


POS = "Aria sent 3 maps to Milo"
NEG = "Aria did not send 3 maps to Milo"
OTHER = "Milo was sent 3 maps by Aria"


@pytest.mark.parametrize(
    "shell,status",
    [
        ("The clerk confirmed that {}.", "asserted"),
        ("The rumor that {} remains unverified.", "reported"),
        ("Was it confirmed that {}?", "questioned"),
        ("The plan was that {}.", "planned"),
        ("Suppose {}.", "hypothetical"),
        ("Zqx {}.", "unknown"),
    ],
)
def test_commitment(model, shell, status):
    for phrase in (POS, NEG):
        text = shell.format(phrase)
        row = c.infer(model, text)
        assert row["identity"] == "none"
        (event,) = row["mentions"]
        assert text[slice(*event["span"])] == phrase
        assert event["scope"] == status


@pytest.mark.parametrize(
    "core",
    (
        POS,
        NEG,
        OTHER,
        "Milo was not actually sent three maps by Aria",
        "Aria promptly sent Milo 3 maps",
        "Three maps were sent to Milo by Aria",
    ),
)
def test_core(model, core):
    text = core + "."
    assert c.infer(model, text)["mentions"] == [
        {"span": [0, len(core)], "scope": "asserted"}
    ]


@pytest.mark.parametrize(
    "cue,relation",
    [
        ("", "unknown"),
        ("For the same transfer, ", "same"),
        ("For a separate event, ", "distinct"),
    ],
)
def test_reference_not_overlap(model, cue, relation):
    text = f"{POS}. {cue}{OTHER}."
    row = c.infer(model, text)
    assert row["identity"] == relation
    assert [r["scope"] for r in row["mentions"]] == ["asserted"] * 2


def test_mixed(model):
    text = f"{NEG}. The rumor that {OTHER} remains unverified."
    row = c.infer(model, text)
    assert [r["scope"] for r in row["mentions"]] == ["asserted", "reported"]
    assert row["identity"] == "unknown"


def test_limits(model):
    for text in ("Aria sent 3 maps.", f"{POS}. {POS}. {OTHER}."):
        assert c.infer(model, text) == {"mentions": [], "identity": "none"}
    for text in (None, "", "A" * 4097):
        with pytest.raises(ValueError):
            c.infer(model, text)
    assert [m["states"] for m in c.receipt(model)["heads"]] == [6, 108]
