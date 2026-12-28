"""Safety and accounting invariants for the reference-only identity reader."""

import json

import pytest
from q53_data import HERE
from q63_identity import evaluate, predict

FIRST = "Aria sent 3 maps to Milo"
SECOND = "Milo was sent three maps by Aria"


def example(link, other=SECOND):
    text = f"{FIRST}. {link} {other}."
    return text, [
        {"span": [0, len(FIRST)]},
        {"span": [text.rindex(other), len(text) - 1]},
    ]


@pytest.mark.parametrize(
    ("hint", "expected"),
    [
        ("Two reports of a single disputed shipment.", "same"),
        ("Another account describes that transfer.", "same"),
        ("The transfers were unrelated.", "distinct"),
        ("These accounts concern two alleged transactions.", "distinct"),
        ("The same report mentions a different transaction.", "distinct"),
        ("A separate document covers this very transfer.", "same"),
        ("", "unknown"),
        ("A second report.", "unknown"),
        ("The same shipment number.", "unknown"),
        ("Two transfer receipts.", "unknown"),
        ("The same record and the same sender.", "unknown"),
        ("Were these separate transfers?", "unknown"),
        ("It isn't clear if this is one event.", "unknown"),
        ("We can't tell whether this is the same dispatch.", "unknown"),
        ("They refer to one loan or two.", "unknown"),
        ("The same transfer. A separate transfer.", "unknown"),
        ("One event per receipt.", "unknown"),
        ("The first transaction.", "unknown"),
    ],
)
def test_bind_to_event(hint, expected):
    assert predict(*example(hint)) == expected


def test_mask_and_cardinality():
    for other in (FIRST, "one event", "Aria did not send 3 maps to Milo"):
        text, spans = example("", other)
        assert predict(text, spans) == "unknown"
        assert predict(text, spans[:1]) == "none"
        assert predict(text, spans + spans) == "none"
        with pytest.raises(ValueError, match="spans"):
            predict(text, spans[::-1])
    assert (
        predict(
            *example("A single disputed event.", "Aria did not send 3 maps to Milo")
        )
        == "same"
    )


def test_no_cross_row_inference(tmp_path):
    # Same report under every label. No reader may infer by elimination.
    path = tmp_path / "triplets.json"
    rows = [
        {"group": "A", "text": example("A single transfer.")[0], "identity": identity}
        for identity in ("same", "unknown", "distinct")
    ]
    path.write_text(json.dumps(rows))
    out = evaluate(path)
    assert [x["q63"] for x in out["rows"]] == ["same"] * 3
    score = out["scores"]["q63"]
    assert score["correct"] == 1 and score["full_triplets"] == 0
    assert score["false_resolutions"] == score["reversed_links"] == 1
    assert score["wrong_calls"] == 2 and score["coverage"] == 1
    for row in rows:
        row["text"] = FIRST
    path.write_text(json.dumps(rows))
    for score in evaluate(path)["scores"].values():
        assert score["correct"] == score["abstentions"] == score["calls"] == 0
        assert score["segmentation_failures"] == 3
    path.write_text(json.dumps(rows[:2]))
    with pytest.raises(ValueError, match="triplets"):
        evaluate(path)


def test_previous_development_counts():
    out = evaluate(HERE / "q62_links.json")
    assert out["n"] == 48 and out["groups"] == 16
    assert out["scores"]["local"]["correct"] == 30
    assert out["scores"]["joint"]["correct"] == 27
    for score in out["scores"].values():
        assert score["correct_calls"] + score["correct_unknown"] == score["correct"]
        assert (
            score["calls"] + score["abstentions"] + score["segmentation_failures"] == 48
        )
        assert score["correct_calls"] + score["wrong_calls"] == score["calls"]
