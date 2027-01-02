"""Offline Q66d parser and role regressions. No raw vectors, downloads or spaCy."""

import json

import pytest
from q66d_span import alternatives, cautious, extract, tokens
from q66d_span_parse import CASES, PANELS
from q66d_span_study import RESULT, TRACE, compare_roles, literal, receive, replay

CASES_BY_ID = {r["id"]: r for r in json.loads(CASES.read_bytes())}


@pytest.mark.parametrize("case", CASES_BY_ID)
def test_binding(case):
    r = CASES_BY_ID[case]
    trace = extract(
        r["text"], **{k: r.get(k) for k in ("author", "recipient", "anchor")}
    )
    assert trace["verified"] is False
    assert trace["deferred"] == (r["target"] == "defer")
    assert [e["frame"] for e in trace["events"]] == r["facts"]
    for event in trace["events"]:
        assert not event["verified"]
        assert event["span"] == event["evidence"]["verb"]["span"]
        assert receive(literal(event["frame"])) == event["frame"]


def test_day_alternatives():
    assert alternatives("03/04/2021", None) == ["2021-03-04", "2021-04-03"]
    assert alternatives("yesterday", ["2025-01-01", "2024-03-01"]) == [
        "2024-02-29",
        "2024-12-31",
    ]
    assert alternatives("yesterday", "0001-01-01") == ["unknown"]
    assert alternatives("tomorrow", "9999-12-31") == ["unknown"]
    assert alternatives("yesterday", None) == ["unknown"]


def test_replay_indices_and_provenance():
    traces = {}
    assert replay(traces=traces) == json.loads(RESULT.read_bytes())
    assert traces == json.loads(TRACE.read_bytes())
    assert sum(map(len, traces.values())) == 164
    for group, path in PANELS.items():
        for row in json.loads(path.read_bytes()):
            text = row["text"]
            words = tokens(text)
            assert all(
                0 <= w.head < len(words)
                and 0 <= w.sent <= w.i
                and text[slice(*w.span)] == w.text
                for w in words
            )
            if group == "evidence":
                continue
            trace = extract(
                text,
                author=row.get("author"),
                recipient=row.get("recipient"),
                anchor=row.get("anchor", row.get("date")),
            )
            events = trace["events"]
            for event in events:
                evidence = event["evidence"]
                for role in ("actor", "verb", "recipient", "item", "count"):
                    if role == "count" and event["frame"]["count"] is None:
                        assert evidence[role] is None
                        continue
                    assert text[slice(*evidence[role]["span"])].strip()
                for ref in evidence["day"]:
                    assert text[slice(*ref["span"])] == ref["phrase"]
                assert bool(evidence["negative"]) == event["frame"]["negative"]


def test_no_credit_for_swap_and_duplicate():
    f = CASES_BY_ID["people-01"]["facts"][0]
    swapped = dict(f, actor=f["recipient"], recipient=f["actor"])
    score = compare_roles([f], [swapped, swapped])
    assert (
        score["predicate_matches"]
        == score["role_swaps"]
        == score["duplicate_extras"]
        == 1
    )
    assert score["allocation_matches"] == 0 and score["unsupported_allocations"] == 2
    assert compare_roles([f], [dict(f, verb="give")])["allocation_matches"] == 1
    with pytest.raises(ValueError):
        receive(literal(f) + " ")
    with pytest.raises(ValueError):
        literal(dict(f, count=True))
    with pytest.raises(ValueError):
        literal(dict(f, negative=1))
    with pytest.raises(ValueError):
        receive("SSM/7 []")


def test_exposed_failures_are_replayable():
    rows = json.loads(PANELS["lists"].read_bytes())
    for r in rows:
        if r["id"] in {"attribution-c", "two-labels-c"}:
            assert extract(r["text"])["events"]
            assert cautious(r["text"])["deferred"]


def test_cached_graph_retains_no_surfaces():
    from q66d_span import cache

    assert len(cache()) == 239
    for rows in cache().values():
        for start, end, pos, dep, head, sent in rows:
            assert 0 <= start < end and 0 <= head < len(rows) and 0 <= sent < len(rows)
            assert pos.isupper() and dep
