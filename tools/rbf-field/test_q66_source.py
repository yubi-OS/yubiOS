"""Independent unit examples, without labels from the evaluation panels."""

import pytest
from q66_source import asserted, chunks, extract, parse_return, render, resolve, verdict


def test_rollover_and_unknown():
    assert resolve("yesterday", "2024-03-01") == "2024-02-29"
    assert resolve("next Tuesday", "2024-12-31") == "2025-01-07"
    assert resolve("2026-02-29") == "unknown"
    assert resolve("yesterday") == "unknown"
    assert resolve("Monday", "2026-12-30") == "unknown"


def test_scope_and_conflict():
    s = "Lee sent 7 photos to Tim on 2024-01-01."
    (f,) = asserted(extract(s))
    denial = {**f, "negative": True}
    assert verdict([f], {**f, "day": None}) == "supported"
    assert verdict([denial], {**f, "day": None}) == "unresolved"
    assert verdict([denial], f) == "contradicted"
    assert verdict([f, denial], f) == "conflict"
    assert verdict([f], {**f, "day": "unknown"}) == "unresolved"
    assert verdict([f], {**f, "day": "2024-01-02"}) == "unresolved"
    assert verdict([{**denial, "day": None}], f) == "contradicted"
    assert not asserted(extract(s + " Lee did not send 7 photos to Tim on 2024-01-01."))
    assert (
        len(asserted(extract(s + " Lee did not send 7 photos to Tim on 2024-01-02.")))
        == 2
    )


@pytest.mark.parametrize(
    "intro",
    [
        "If ",
        "Did ",
        "A rumour said ",
        "The log did not confirm that ",
        "The clerk wondered whether ",
    ],
)
def test_defer(intro):
    assert not asserted(extract(intro + "Faye handed over 2 parcels to Lou."))


def test_attachment_and_return():
    text = "On 2024-01-03 the log confirmed that Eli did not dispatch 2 letters to Pia on 2024-01-02."
    record = extract(text)
    (f,) = asserted(record)
    assert f["day"] == "2024-01-02" and f["negative"] and f["actor"] == "Eli"
    assert parse_return(render(f)) == f
    assert not asserted(
        extract("Eli did not dispatch 2 letters to Pia on Monday morning.")
    )
    assert not record["verified"]
    a, b = record["events"][0]["span"]
    assert text[a:b] == "Eli did not dispatch 2 letters to Pia"


def test_receipt_requires_sender():
    assert not asserted(
        extract("I received a letter.", author="Yang", recipient="Diaz")
    )
    (f,) = asserted(extract("I received your letter.", author="Yang", recipient="Diaz"))
    assert f["actor"] == "Diaz" and f["recipient"] == "Yang"
    assert f == parse_return(render(f))
    with pytest.raises(ValueError):
        parse_return("The letter was received to Diaz by Yang.")


def test_chunk_and_offsets():
    text = ("Notes. " * 900) + "Cora sent 7 maps to Alba yesterday."
    assert "".join(c for _, c in chunks(text)) == text
    results = extract(text)
    a, b = results["events"][0]["span"]
    assert text[a:b] == "Cora sent 7 maps to Alba"
    assert asserted(results)[0]["day"] == "unknown"
