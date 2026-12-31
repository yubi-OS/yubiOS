"""Q66c scope invariants. Exercise interpretation and literal delivery separately."""

import pytest
import q66b_reader as codec
from q66_source import asserted
from q66c_scope import extract


def read(text):
    trace = extract(text, anchor="2032-03-01")
    assert not trace["verified"]
    for e in trace["events"]:
        frame = e["frame"]
        assert not e["verified"] and codec.decode(codec.encode(frame)) == frame
        for key in ("actor", "recipient", "item"):
            assert text[slice(*e["links"][key])] == frame[key]
    return trace


@pytest.mark.parametrize(
    "intro",
    [
        "Pia gave 3 cups and 8 pens to Bo and Lev, respectively.",
        "3 cups and 8 pens were given to Bo and Lev, respectively, by Pia.",
        "The ledger confirms that Pia gave 3 cups and 8 pens to Bo and Lev respectively.",
    ],
)
def test_paired_lists(intro):
    trace = read(intro)
    assert [(e["item"], e["recipient"]) for e in asserted(trace)] == [
        ("cups", "Bo"),
        ("pens", "Lev"),
    ]


def test_one_noun():
    trace = read("Bea sold 8 and 5 cups to Ian and Roz respectively.")
    first, second = trace["events"]
    assert first["links"]["item"] == second["links"]["item"]
    assert [f["count"] for f in asserted(trace)] == [8, 5]


@pytest.mark.parametrize("tail", ["each of Bo and Lev", "Bo and Lev each"])
def test_cross_product(tail):
    trace = read("Pia sent 3 cups and 8 pens to " + tail + ".")
    assert sorted((f["recipient"], f["count"]) for f in asserted(trace)) == [
        ("Bo", 3),
        ("Bo", 8),
        ("Lev", 3),
        ("Lev", 8),
    ]


def test_item_owner_and_offsets():
    report = "The draft omitted six chairs. Yesterday, Pia sent 3 cups dated 2029-01-11 and 8 pens printed on 2031-05-02 to Bo."
    trace = read(report)
    assert [f["day"] for f in asserted(trace)] == ["2032-02-29"] * 2
    for e, day in zip(trace["events"], ["2029-01-11", "2031-05-02"], strict=True):
        event, item = e["clocks"]
        assert event["role"] == "event" and report[slice(*event["span"])] == "Yesterday"
        assert item["role"] == "item" and report[slice(*item["span"])].endswith(day)
    unanchored = read("Pia sent 3 cups and 8 pens dated 2032-09-20 to Bo.")
    assert [f["day"] for f in asserted(unanchored)] == [None, None]


def test_polarity():
    d = read("Pia did not send 3 cards or 8 books to Bo.")
    assert [f["negative"] for f in asserted(d)] == [True, True]


@pytest.mark.parametrize(
    "text",
    [
        "Pia sent 3 cards and 8 books to Bo and Liv.",
        "Pia sent 3 cards to Bo and Liv.",
        "Pia sent 3 cards and 8 books to Bo and Bo respectively.",
        "Pia sent 3 cards and 8 books to Bo, Liv and Yan respectively.",
        "Pia sent 3 cards and 8 books to Bo and Liv respectively?",
        "Pia sent 3 cards or 8 books to Bo.",
        "Pia did not send 3 cards and 8 books to Bo.",
        "The records do not show that Pia sent 3 cards and 8 books to Bo.",
        "Pia sent 3 cards and 8 books to Bo. Or so the rumor goes.",
        "Pia chauffeured 3 cards to Bo.",
        "Pia may have sent 3 cards and 8 books to each of Liv and Bo.",
        "Pia sent 3 cards and 8 books to each of Liv and Bo by 2031-09-12.",
        "Yesterday, Pia sent 3 cards and 8 books to Bo on 2033-08-11.",
    ],
)
def test_abstention(text):
    t = read(text)
    assert t["deferred"] and t["withheld"] and not asserted(t)


@pytest.mark.parametrize(
    "text",
    [
        "The cabinet contains 3 maps and 9 cups.",
        "The 3 maps and 9 cups are in storage.",
    ],
)
def test_explicit_inventory(text):
    trace = read(text)
    assert not trace["events"] and not trace["deferred"]
