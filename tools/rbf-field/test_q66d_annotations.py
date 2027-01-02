"""Fictitious schema and arithmetic fixtures only. Never annotation evidence."""

import pytest
from q66d_annotations import agreement, digest, freeze, intake, sample, validate


def inventory():
    return [
        {
            "id": str(i),
            "text": f"Fixture number {i}",
            "authors": [f"author{i}"],
            "cluster": str(i),
            "links": [f"thread{i}"],
            "collection": "A" if i < 101 else "B",
            "origin": "human",
            "consent": "private-study-and-aggregate",
            "license_sha256": digest(i),
        }
        for i in range(202)
    ]


def empty(state="missing"):
    return {
        "state": state,
        "events": [],
        "evidence": [] if state == "missing" else [[0, 4]],
        "alternatives": [],
    }


def test_deterministic_and_rights():
    pool = inventory()
    assert len(sample(pool)) == 200 and freeze(pool) == freeze(pool[::-1])
    for field, value in [
        ("origin", "model"),
        ("license_sha256", ""),
        ("consent", "unspecified"),
        ("authors", pool[-1]["authors"]),
        ("links", pool[-1]["links"]),
        ("cluster", pool[-1]["cluster"]),
        ("text", pool[-1]["text"]),
    ]:
        with pytest.raises(ValueError):
            sample([dict(pool[0], **{field: value}), *pool[1:]])
    with pytest.raises(ValueError):
        sample(pool[:150])


def test_intake():
    pool = inventory()
    labels = {r["id"]: empty() for r in sample(pool)}
    doc = next(iter(labels))
    first = {
        "labels": labels,
        "custodian_freeze": freeze(pool),
        "reviewer": "Alpha",
        "human": True,
        "blind": True,
    }
    second = dict(first, reviewer="Beta", labels={**labels, doc: empty("absence")})
    report = intake(pool, first, second)
    assert report["A"]["raw"] == 0.99 and report["A"]["kappa"] == 0
    assert report["B"]["kappa"] is None and report["B"]["event_f1"] is None
    assert not report["adjudicated"] and report["disputes"] == 1
    resolution = {
        "reviewer": "Third",
        "blind": True,
        "human": True,
        "passes": report["passes"],
        "custodian_freeze": report["freeze"],
        "decisions": {doc: {"reason": "missing support", "label": empty()}},
    }
    assert intake(pool, first, second, resolution)["gold"] == digest(labels)
    for bad in (
        dict(second, reviewer="alpha"),
        dict(second, labels={}),
        dict(second, blind=False),
        dict(second, human=False),
        dict(second, custodian_freeze={}),
    ):
        with pytest.raises(ValueError):
            intake(pool, first, bad)
    for bad in (
        dict(resolution, reviewer="Beta"),
        dict(resolution, passes=[]),
        dict(resolution, decisions={}),
    ):
        with pytest.raises(ValueError):
            intake(pool, first, second, bad)


def test_event_matching():
    e = {
        "span": [0, 5],
        "actor": "A",
        "recipient": "B",
        "owner": "A",
        "verb": "send",
        "identity": "0.1",
        "sense": "send.01",
        "item": "book",
        "count": 1,
        "negative": True,
        "scope": "event",
        "anchor": None,
        "day": "unknown",
    }
    a = dict(empty("asserted"), events=[e])
    b = dict(a, events=[e, dict(e, identity="0.2", item="map")])
    row = inventory()[0]
    validate(row, b)
    scores = agreement([(a, b), (empty(), empty())])
    assert scores["same_state"] == 2 and scores["document_exact"] == 1
    assert (
        scores["nonempty"] == 1
        and scores["nonempty_exact"] == 0
        and scores["event_f1"] == 2 / 3
    )
    for bad in (
        dict(a, events=[e, e]),
        dict(a, state="absence"),
        dict(a, evidence=[[3, 80]]),
        dict(a, events=[dict(e, count=True)]),
        empty("defer"),
    ):
        with pytest.raises(ValueError):
            validate(row, bad)
