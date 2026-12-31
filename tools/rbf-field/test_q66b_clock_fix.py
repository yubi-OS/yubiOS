"""Post-exposure checks for receipt time across nominal conjunctions."""

import pytest
import q66_source as src
import q66b_clock_fix as diagnostic
import q66b_reader as frozen

META = {"anchor": "2028-03-01", "author": "Ari", "recipient": "Jolene"}


@pytest.mark.parametrize(
    "tail",
    [
        "Chris's letter yesterday.",
        "Chriss letter yesterday--we have the package.",
        "his letter on 2028-02-29.",
        "her letter on February 29, 2028.",
        "their note yesterday and on 2028-02-29.",
    ],
)
def test_overt_day_wins(tail):
    text = "I just received yours and " + tail
    old = frozen.extract(text, **META)
    assert src.asserted(old)[0]["day"] == "2028-03-01"
    updated = diagnostic.extract(text, **META)
    assert src.asserted(updated) == [{**src.asserted(old)[0], "day": "2028-02-29"}]
    assert not updated["verified"]
    e = updated["events"][0]
    assert e["context"][1] == e["clocks"][-1]["span"][1]
    assert frozen.decode(frozen.encode(e["frame"])) == e["frame"]


@pytest.mark.parametrize(
    "text",
    [
        "I just received yours and her letter yesterday and today.",
        "I received yours today and his letter yesterday.",
        "I just received yours yesterday and today.",
    ],
)
def test_competing_dates_defer(text):
    out = diagnostic.extract(text, **META)
    assert out["deferred"] and not out["events"]


@pytest.mark.parametrize(
    "tail",
    [
        "wrote again yesterday.",
        "her letter dated yesterday.",
        "her letter yesterday arrived in town.",
        "yesterday I sent 3 maps to Tim.",
        "her letter. Yesterday I sent 3 maps to Tim.",
        "Will mailed 3 books to Jack yesterday.",
    ],
)
def test_no_clock_theft(tail):
    text = "I just received yours and " + tail
    assert diagnostic.extract(text, **META) == frozen.extract(text, **META)


def test_missing_clock():
    out = diagnostic.extract(
        "I just received yours and her letter yesterday.", **{**META, "anchor": None}
    )
    assert src.asserted(out)[0]["day"] == "unknown"
