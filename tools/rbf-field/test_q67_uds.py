"""Synthetic controls and aggregate checks only. No EWT text in CI."""

import json

import pytest
import q67_uds as uds
from q67_trace import ROOT


def test_undefined_and_asymmetric_pairing():
    assert uds.agreement([])["raw"] is None
    assert uds.agreement([(1, 1)])["kappa_columns"] is None
    r = uds.agreement([(0, 1), (0, 1), (1, 1), (0, 0)])
    assert r["raw"] == 0.5
    assert r["kappa_columns"] == 0.2
    assert r["kappa_pooled"] == 0
    assert r["table"] == [[1, 2], [0, 1]]
    with pytest.raises(ValueError):
        uds.agreement([(-1, 0)])


def labels(space, entries):
    labels = {"value": {}, "confidence": {}}
    for key, value, confidence in entries:
        name = f"{space}-annotator-{key}"
        labels["value"][name] = value
        labels["confidence"][name] = confidence
    return labels


def test_missing_rating_and_nonadjudication():
    def fact(*entries):
        return (
            "x",
            (3, 7, "send"),
            {"factuality": {"factual": labels("factuality", entries)}},
        )

    records = [
        fact((11, 1, 4), (2, 0, 0)),
        fact((11, 1, 4), (2, 1, 1)),
        fact((11, 0, 4)),
    ]
    prediction = {"span": [3, 7], "scope": "asserted", "frame": {"verb": "give"}}
    r = uds.factuality(records, {"x": [prediction]})
    assert r["table"] == [[0, 1], [0, 1]]
    assert r["singleton"] == 1 and r["pairs"] == 2
    assert r["positive_anchor_f1"] == 2 / 3
    assert r["asserted_same_lemma"] == 0 and r["traced"] == 3
    assert r["disagreements"] == 1
    with pytest.raises(ValueError):
        uds.ratings({"value": {"x": 1}, "confidence": {}}, "factuality")


def test_edge_anchor_and_applicability():
    spans = [(0, 3, "ann", "PROPN"), (4, 8, "send", "VERB")]
    assert uds.anchor("s-semantics-pred-2%%s-semantics-arg-1", "s", spans, True) == (
        4,
        8,
        "send",
    )
    with pytest.raises(ValueError):
        uds.anchor("s-semantics-pred-2%%t-semantics-arg-1", "s", spans, True)
    with pytest.raises(ValueError):
        uds.anchor("s-semantics-pred-0", "s", spans, False)
    key = "instigation"
    role = labels("protoroles", [(1, 3, 1), (2, 0, 0)])
    r = uds.roles([("s", (4, 8, "send"), {"protoroles": {key: role}})])[key]
    assert r["applicability"]["disagreements"] == 1
    assert r["both_applicable"]["pairs"] == 0
    assert r["both_applicable"]["raw"] is None


def test_published_overlap_recount():
    data = json.loads((ROOT / "q67-review/uds.json").read_bytes())
    assert data["sha256"] == uds.HASHES
    for split, n in (("dev", 2002), ("test", 2077)):
        d = data[split]
        assert d["intake"]["sentences"] == n
        for k in ("all", "six_plus_receive"):
            r = d[k]
            assert r["predicates"] == r["pairs"] + r["singleton"]
            assert r["asserted_same_lemma"] <= r["traced"] <= r["predicates"]
            repeated = [
                (i, j)
                for i, row in enumerate(r["table"])
                for j, count in enumerate(row)
                for _ in range(count)
            ]
            assert uds.agreement(repeated).items() <= r.items()
        for prop in d["properties"].values():
            assert (
                prop["applicability"]["table"][1][1] == prop["both_applicable"]["pairs"]
            )
