"""Sign, argument and day safety for the separate follow-up reader."""

import pytest
import q66_revision as revised
from q66_evaluate import counts, interval
from q66_source import asserted, verdict


@pytest.mark.parametrize(
    ("completion", "sign"),
    [
        ("did not occur", True),
        ("never happened", True),
        ("took place", False),
        ("was completed", False),
    ],
)
def test_nominal(completion, sign):
    t = f"The shipment of 8 motors from Lou to Kai {completion} on 2024-02-29."
    result = revised.extract(t)
    (frame,) = asserted(result)
    assert frame["negative"] is sign
    assert frame["day"] == "2024-02-29"
    assert frame["verb"] == "ship"
    assert revised.decode(revised.encode(frame)) == frame
    assert not result["verified"]


@pytest.mark.parametrize(
    "ctx", ["was under consideration", "was possible", "was proposed", "was scheduled"]
)
def test_modal_defer(ctx):
    assert not asserted(
        revised.extract(f"The donation of 8 radios from Ivy to Roger {ctx}.")
    )


def test_show_and_clock():
    t = "On 2023-08-08 the record showed that Jin showed 2 maps to Ava on 2023-08-06."
    (frame,) = asserted(revised.extract(t))
    assert frame["verb"] == "show" and frame["day"] == "2023-08-06"
    assert verdict([frame], dict(frame, day="2023-08-08")) == "unresolved"


def test_receipt_day():
    (frame,) = asserted(
        revised.extract(
            "Your letter of yesterday was just received.",
            author="Jen",
            recipient="Sasha",
            anchor="2026-01-02",
        )
    )
    assert frame["actor"] == "Sasha" and frame["day"] == "2026-01-02"
    assert revised.decode(revised.encode(frame)) == frame


def test_duplicate_and_undefined():
    (f,) = asserted(revised.extract("Paco showed 2 maps to Lia."))
    c = counts([f], [f, f])
    assert c["matched"] == 1 and c["exact"] == 0
    empty = counts([], [])
    a = interval([{"block": "doc", "q65e": empty, "returned": empty}], "f1")
    assert not a["pass"] and a["valid_draws"] == 0
