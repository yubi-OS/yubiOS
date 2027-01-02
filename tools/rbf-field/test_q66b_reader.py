"""Q66b source checks. Artificial development contrasts only."""

import pytest
import q66b_reader as reader
from q66_source import asserted


def single(text, **meta):
    result = reader.extract(text, **meta)
    assert not result["verified"] and not result["deferred"]
    assert len(result["events"]) == 1
    event = result["events"][0]
    assert not event["verified"] and event["status"] == "asserted"
    frame = event["frame"]
    assert reader.decode(reader.encode(frame)) == frame
    return event


@pytest.mark.parametrize(
    "text",
    [
        "Reina did not show Cora three cards.",
        "3 cards were not shown to Cora by Reina.",
        "Cora was not shown 3 cards by Reina.",
        "To Cora, Reina did not show 3 cards.",
        "The ledger showed that Reina did not show Cora 3 cards.",
        "The showing of 3 cards from Reina to Cora did not occur.",
    ],
)
def test_negation_of_transfer(text):
    f = single(text)["frame"]
    assert f == {
        "actor": "Reina",
        "recipient": "Cora",
        "count": 3,
        "item": "cards",
        "verb": "show",
        "negative": True,
        "day": None,
    }


@pytest.mark.parametrize(
    "text",
    [
        "The ledger did not show that Reina sent Cora 3 cards.",
        "The ledger could not confirm that Reina sent Cora 3 cards.",
        "Reina did not confirm that Cora sent 3 cards to Owen and Erik sent 5 maps to Uma.",
        "A rumor suggested Reina sent Cora 3 cards.",
        "If Reina sent 3 cards to Cora and Erik mailed Uma 5 maps, the list is complete.",
        "Reina showed Cora 3 cards before 2027-05-12.",
        "Reina did not show Cora 3 cards at 11:40 on 2027-05-12.",
        "Reina did not show Cora 3 cards last night.",
        "Did Reina show Cora 3 cards?",
        "The shipment of 3 cards from Reina to Cora was recorded.",
        "The shipment of 3 cards from Reina to Cora was not confirmed.",
        "The shipment of 3 cards from Reina to Cora was proposed.",
        "He showed Cora 3 cards.",
        "She said, “I mailed Cora 3 cards.”",
        "On 2027-05-12, Reina mailed Cora 3 cards on 2027-05-13.",
    ],
)
def test_withhold(text):
    result = reader.extract(text)
    assert result["deferred"] and result["withheld"]
    assert not result["events"]


def test_trigger_and_date_pointers():
    text = "On May 8, 2029, the ledger showed that Uma relayed 6 notes dated 2027-11-15 to Rosa on 2028-09-19."
    e = single(text)
    assert e["frame"]["day"] == "2028-09-19"
    assert [c["role"] for c in e["clocks"]] == ["other", "other", "event"]
    assert {k: text[slice(*s)] for k, s in e["links"].items()} == {
        "actor": "Uma",
        "recipient": "Rosa",
        "verb": "relayed",
        "count": "6",
        "item": "notes",
    }


def test_shared_roles_and_local_override():
    text = "On 2028-02-29, Ada sent 2 cards to Max and 3 letters to Ying and did not give Ned 6 notes on 2028-03-01."
    out = reader.extract(text)
    assert [
        (f["actor"], f["recipient"], f["count"], f["verb"], f["negative"], f["day"])
        for f in asserted(out)
    ] == [
        ("Ada", "Max", 2, "send", False, "2028-02-29"),
        ("Ada", "Ying", 3, "send", False, "2028-02-29"),
        ("Ada", "Ned", 6, "give", True, "2028-03-01"),
    ]
    e1, e2, e3 = out["events"]
    assert e1["links"]["actor"] == e3["links"]["actor"]
    assert e1["links"]["verb"] == e2["links"]["verb"]


def test_date_anchors_and_owner():
    text = "I forwarded 4 documents to you yesterday."
    event = single(text, anchor="2029-01-01", author="Bernie", recipient="Kala")
    f = event["frame"]
    assert event["owner"] == f["actor"] == "Bernie"
    assert f["recipient"] == "Kala" and f["day"] == "2028-12-31"
    assert single(text, author="Bernie", recipient="Kala")["frame"]["day"] == "unknown"
    assert not asserted(reader.extract(text))


def test_conflict_empty_and_partial():
    report = (
        "Ned sent Zoe 2 maps on 2028-01-01. Ned did not send Zoe 2 maps on 2028-01-01."
    )
    out = reader.extract(report)
    assert not out["deferred"]
    assert [e["status"] for e in out["events"]] == ["conflict", "conflict"]
    assert not asserted(out)
    assert not reader.extract("The window opened.")["deferred"]
    out = reader.extract("Ned said Zoe sent 3 maps to Ken. Nate sent 4 maps to Joe.")
    assert len(asserted(out)) == 1 and out["withheld"]


def test_alias_in_document_only():
    text = "William (Will) shipped Loïc 2 bikes. Will shipped 3 bikes to Ève."
    assert [f["actor"] for f in asserted(reader.extract(text))] == [
        "William",
        "William",
    ]
    assert single("Will shipped 3 bikes to Ève.")["frame"]["actor"] == "Will"


@pytest.mark.parametrize("v", sorted(reader.EXTRA))
def test_extended_passives(v):
    f = single(
        f"3 bundles were {reader.PARTS[v]} to Aida by Héctor yesterday.",
        anchor="2028-03-01",
    )["frame"]
    assert f["verb"] == v and f["day"] == "2028-02-29"
    assert reader.decode(reader.encode({**f, "negative": True})) == {
        **f,
        "negative": True,
    }


def test_validation():
    with pytest.raises(ValueError):
        reader.extract("")
    with pytest.raises(ValueError):
        reader.extract("A word", anchor="2099-02-29")
    with pytest.raises(ValueError):
        reader.decode("Unstructured")
