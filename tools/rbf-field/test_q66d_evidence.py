"""OMN-258/266. Falsify unsafe projections, unsupported premises and silent answers."""

import json

import pytest
import q59_joint as q59
import q66d_evidence as e
import q66d_evidence_joint as j


@pytest.mark.parametrize(
    "text",
    [
        "No transfer occurred between Mira and Jo.",
        "There were no transfers between Mira and Jo.",
    ],
)
def test_pair_absence(text):
    answer = e.extract(text)
    assert e.receive(e.send(answer)) == ("absence", ["Mira", "Jo"], [])
    for unsafe in (
        '"' + text + '"',
        text + " Mira sent 4 maps to Jo.",
        text.replace("Jo", "Mira"),
        "Maybe " + text,
    ):
        assert e.state(e.extract(unsafe)) != "absence"


def test_refuse_invalid_envelopes():
    trace = e.extract("No transfer occurred between Mira and Jo.")
    with pytest.raises(ValueError):
        e.send(dict(trace, verified=True))
    with pytest.raises(ValueError):
        e.send(dict(trace, deferred=True))
    with pytest.raises(ValueError):
        e.receive(json.dumps([e.STATUS["absence"], None, []]))
    with pytest.raises(ValueError):
        e.receive(json.dumps([e.STATUS["defer"], ["Mira", "Jo"], []]))


def test_signed_contrasts_and_silence():
    for row in e.panel():
        trace = e.extract(row["text"])
        score, label = e.score(row, trace)
        assert label == row["target"]
        assert score["exact"] and not score["return_failures"]
        assert not score["false_absence"]
        if row["kind"] == "mixed":
            assert [x[1]["negative"] for x in e.receive(e.send(trace))[2]] == [
                False,
                True,
            ]


def test_malformed_delivery_cannot_invent_absence():
    trace = e.extract("Aria sold 3 cards to Hugo.")
    trace["events"][0]["frame"]["verb"] = "unsupported"
    assert e.delivered(trace) == ("defer", [], False)


@pytest.mark.parametrize("pattern,expected", [("MMMN", 11), ("MMNN", 12)])
def test_four_reports(pattern, expected):
    r = j.four(pattern)
    assert (r["partitions"], r["pair_only"], r["pair_and_cap"]) == (expected, 15, 14)
    assert len(r["witnesses"]) == 16
    assert len(r["partition_lines"]) == 4


def test_joint_cannot_be_reconstructed_from_marginals():
    lines = q59.render((0, 3, 5, 1, 3, 6))
    result = j.replay(lines, q59.QUERY)
    assert result["prediction"] == "unknown"
    assert result["joint"] == [["011", False], ["011", True], ["012", True]]


def test_filtered_provenance_rejects_unverified_content():
    lines = q59.render((0, 4, 2, 0, 3, 6))
    text = [lines[0], lines[-1], lines[3]]
    outcome = j.joint(text, q59.QUERY)
    assert outcome["prediction"] == "contradicted"
    assert [x["line"] for x in outcome["evidence"]] == [0, 2]
    for x in outcome["evidence"]:
        assert "\n".join(text)[slice(*x["span"])] == text[x["line"]]
    span, frame, origin = j.propose(text[0])[0]
    bad = (span, dict(frame, count=42), origin)
    for choices in ([], [bad], [([0, 2], frame, origin)]):
        assert (
            j.joint(text, q59.QUERY, reader=lambda _, choices=choices: choices)[
                "prediction"
            ]
            == "defer"
        )
    assert (
        j.joint(text, q59.QUERY, reader=lambda _: [bad, (span, frame, origin)])
        == outcome
    )


def test_budget_and_unsupported_scope():
    lines = q59.render((0, 4, 2, 0, 3, 6))
    assert j.joint(lines, q59.QUERY, budget=1)["prediction"] == "defer"
    assert j.joint([lines[0]] * 7, q59.QUERY)["prediction"] == "defer"
    assert j.joint([*lines, "Missing report."], q59.QUERY)["prediction"] == "defer"
    assert j.joint([], q59.QUERY)["prediction"] == "unknown"


def test_denial_zero_and_inconsistency():
    q = q59.QUERY
    denial = q.replace("sent", "did not send")
    zero = q.replace("3", "0")
    for line in [denial, zero]:
        result = j.replay([line], q)
        assert result["joint"] == [["", False]]
        assert not result["partition_lines"]
    assert j.joint([denial], zero)["prediction"] == "unknown"
    assert j.joint([zero], zero)["prediction"] == "supported"
    assert j.joint([q, denial], q)["prediction"] == "inconsistent"


def test_historical_occurrence_requires_overlap_and_multiplicity():
    f = e.panel()[1]["facts"][0]
    gold = [dict(f, span=[5, 10])] * 2
    assert e._bindings(gold, [([5, 10], f), ([12, 14], f)]) == 1
    assert e._bindings(gold, [([5, 10], dict(f, negative=True))]) == 0


def test_public_receipt():
    traces = {}
    actual = e.run(traces=traces)
    assert actual == e.load(e.RESULT)
    assert traces == e.load(e.TRACE)
    assert sum(len(traces[k]) for k in ("matched", "letters", "archive")) == 192
    assert actual["archive"]["groups"]["empty"]["q66c"]["legacy_empty"] == 1
    for r in actual["letters"]["groups"]["total"].values():
        assert r["extraction_loss"] + r["constraint_withheld"] + r["certified"] == 33
        assert r["n"] == 40
    for deck in actual["joint"]["Q59"][:9]:
        assert deck["prediction"] == (
            "contradicted" if deck["deck"][3] == 0 else "unknown"
        )
