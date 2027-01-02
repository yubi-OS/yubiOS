"""Q66c development tests on the fixed shared-predicate extension."""

import pytest
import q66b_reader as base
import q66c_bind as binding
from q53_data import load
from q66_source import asserted


@pytest.mark.parametrize(
    "text",
    [
        "Imani sent 2 maps and 3 stamps to Val yesterday.",
        "Yesterday, Imani sent Val 2 maps and 3 stamps.",
        "Yesterday, 2 maps and 3 stamps were sent to Val by Imani.",
        "Val was sent 2 maps and 3 stamps by Imani yesterday.",
        "Yesterday, Imani sent two maps and three stamps to Val.",
    ],
)
def test_bound_offsets(text):
    trace = binding.extract(text, anchor="2033-01-01")
    assert not trace["deferred"] and not trace["verified"]
    expected = {
        "actor": "Imani",
        "recipient": "Val",
        "verb": "send",
        "day": "2032-12-31",
        "negative": False,
    }
    assert asserted(trace) == [
        {**expected, "item": "maps", "count": 2},
        {**expected, "item": "stamps", "count": 3},
    ]
    left, right = trace["events"]
    for k in ("actor", "recipient", "verb"):
        assert left["links"][k] == right["links"][k]
    for event in (left, right):
        f = event["frame"]
        assert text[slice(*event["links"]["item"])] == f["item"]
        assert text[slice(*event["conjunct"])].endswith(f["item"])
        assert text[slice(*event["clocks"][0]["span"])].lower() == "yesterday"
        assert not event["verified"] and base.decode(base.encode(f)) == f
    assert left["object_group"] == right["object_group"]


def test_reordered_objects_and_unknown_clock():
    trace = binding.extract(
        "I sent 7 labels, 2 maps, and 3 stamps to you yesterday.",
        author="Mira",
        recipient="Jo",
    )
    assert [(e["frame"]["item"], e["frame"]["count"]) for e in trace["events"]] == [
        ("labels", 7),
        ("maps", 2),
        ("stamps", 3),
    ]
    assert all(
        f["day"] == "unknown" and f["actor"] == "Mira" and f["recipient"] == "Jo"
        for f in asserted(trace)
    )


@pytest.mark.parametrize(
    "text",
    [
        "Imani sent 2 maps and 3 stamps to Val?",
        "Imani sent 2 maps and 3 stamps to Val by 2034-03-01.",
        "Imani sent 2 maps and 3 stamps to Val tomorrow.",
        "It is rumored that Imani sent 2 maps and 3 stamps to Val.",
        "The proposal that Imani sent 2 maps and 3 stamps to Val failed.",
        "Imani did not send Val 2 maps and 3 stamps.",
        "Imani never sent 2 maps and 3 stamps to Val.",
        "Imani sent Val 2 maps or 3 stamps.",
        "Imani sent Val 2 maps and not 3 stamps.",
        "Imani sent 2 maps and 3 stamps to Val yesterday afternoon.",
        "On 2032-01-01, Imani sent 2 maps and 3 stamps to Val on 2032-01-02.",
        "Someone sent 2 maps and 3 stamps to Val.",
        "I sent 2 maps and 3 stamps to you.",
        "They sent 2 maps and 3 stamps to Val.",
        "Imani sent Val 2 maps and 0 stamps.",
        "Imani sent Val 2 maps and 3 maps.",
        "Imani sent 2 maps and 3 stamps to Imani.",
        "Imani sent 2 maps and 3 stamps to Val and Pat.",
        "Imani sent Val 2 maps and 3 stamps were lost.",
        "Imani mailed 2 maps and 3 stamps to Val or Phi.",
        "Imani airlifted 2 maps and 3 stamps to Val.",
    ],
)
def test_do_not_read_a_sibling_as_an_assertion(text):
    trace = binding.extract(text)
    assert not asserted(trace)
    assert trace["deferred"] and trace["withheld"]


def test_unrelated_explicit_clause_survives():
    text = "Imani sent Val 2 maps or 3 stamps. Ana sent 4 hats to Ben."
    trace = binding.extract(text)
    assert [f["actor"] for f in asserted(trace)] == ["Ana"]
    assert trace["withheld"]


def test_separate_recipients_do_not_get_shared():
    text = "Imani sent 2 maps to Val and 3 stamps to Liz."
    assert binding.extract(text) == base.extract(text)
    assert [f["recipient"] for f in asserted(binding.extract(text))] == ["Val", "Liz"]


def test_development_replay():
    result = binding.replay()
    assert result == load(binding.OUTPUT)
    assert (
        result["controlled"]["projection"]["extras"]
        == result["controlled"]["losses"]
        == 0
    )
    assert result["letters"]["projection"]["matched"] == 0
