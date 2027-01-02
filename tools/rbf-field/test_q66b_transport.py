"""SSM1 source envelope, temporal context and caption-only receiver checks."""

import numpy as np
import pytest
import q66b_transport as trial


def example():
    return trial.read(
        {
            "id": "note",
            "date": "2041-01-01",
            "author": "Émile",
            "recipient": "Ágata",
            "text": "I sent 2 notes to you yesterday.\nÉmile gave 5 coins to Ágata.",
        }
    )


def test_fixed_sample_and_no_label_input():
    cell = {
        "case": "clock",
        "predicate": "known",
        "people": "novel",
        "id": "first",
        "text": "Test.",
    }
    repeat = {**cell, "id": "second", "facts": [1]}
    alternate = {**cell, "id": "third", "people": "known"}
    prose = {"text": "Excerpt.", "id": "fourth"}
    assert trial.sample([cell, repeat, alternate], [prose]) == [cell, alternate, prose]
    assert trial.read(cell) == trial.read({**cell, "facts": [1]})
    assert trial.stream([trial.read(cell), trial.read(repeat)]) == ["Test."]


def bank(rec):
    texts = trial.stream([rec])
    return dict(
        zip(texts, np.eye(len(texts), trial.codec.WIDTH, dtype="<f4"), strict=True)
    )


def test_raw_and_trace_return():
    rec = example()
    assert len(rec["returns"]) == 2
    assert rec["trace"]["events"][0]["frame"]["day"] == "2040-12-31"
    x = bank(rec)
    x[rec["returns"][1]["caption"]] = -x[rec["text"]]
    result = trial.literal(rec, x)
    assert [p["one_minus_cosine"] for p in result["pairs"]] == [1, 2]
    summary = trial.summarize([result])
    assert summary["literal_exact"] == 2 and summary["mean_one_minus_cosine"] == 1.5


def test_decode_never_uses_original_frame():
    rec = example()
    rec["returns"][1]["caption"] = "Nothing recoverable."
    result = trial.literal(rec, bank(rec))
    assert trial.summarize([result])["literal_exact"] == 1
    rec["returns"].pop()
    with pytest.raises(ValueError, match="wrong caption"):
        trial.literal(rec, bank(rec))


def test_wrong_clock_changes_trace():
    rec = example()
    rec["context"]["anchor"] = "2041-01-02"
    with pytest.raises(ValueError, match="trace"):
        trial.literal(rec, bank(rec))


@pytest.mark.parametrize(
    ("text", "state"),
    [
        ("No air traffic.", "empty"),
        ("Did Tom send 4 coins to Jill?", "deferred"),
        ("Tom sent 4 coins to Jill. Tom did not send 4 coins to Jill.", "conflict"),
    ],
)
def test_no_caption(text, state):
    rec = trial.read({"id": "safety", "text": text})
    result = trial.literal(rec, bank(rec))
    assert result["state"] == state
    assert not result["pairs"]
    assert trial.summarize([result])["mean_one_minus_cosine"] is None


def test_private_input_errors(tmp_path):
    rec = example()
    x = bank(rec)
    texts = list(x)
    trial.save(tmp_path / "source.json", texts)
    path = tmp_path / "source.f32"
    with pytest.raises(ValueError, match="order"):
        trial.vectors(tmp_path, texts[::-1])
    path.write_bytes(b"short")
    with pytest.raises(ValueError, match="size"):
        trial.vectors(tmp_path, texts)
    first = x[texts[0]]
    for bad in (np.nan, 0):
        first[0] = bad
        np.stack(list(x.values())).tofile(path)
        with pytest.raises(ValueError, match="non-finite or zero"):
            trial.vectors(tmp_path, texts)
    first[0] = 1.0
    np.stack(list(x.values())).tofile(path)
    assert all(
        np.array_equal(x[t], v) for t, v in trial.vectors(tmp_path, texts).items()
    )
