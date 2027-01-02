"""Synthetic row invariants only. No trained reader or human labels involved."""

from collections import Counter
from datetime import date

import q67e_fallback as fixture


def test_fixture_populations():
    rows = fixture.panel()
    assert (
        len(rows)
        == len({r["id"] for r in rows})
        == len({r["text"] for r in rows})
        == 384
    )
    assert all(r["origin"] == "synthetic" for r in rows)
    sets = {}
    for collection in ("A", "B"):
        sample = [r for r in rows if r["collection"] == collection]
        clusters = Counter(r["cluster"] for r in sample)
        assert len(clusters) == 32 and set(clusters.values()) == {6}
        assert Counter(r["state"] for r in sample) == {
            "asserted": 144,
            "defer": 18,
            "conflict": 6,
            "absence": 6,
            "missing": 6,
            "planned": 6,
            "reported": 6,
        }
        targets = [
            e for row in sample if row["state"] == "asserted" for e in row["events"]
        ]
        assert len(targets) == 174
        assert sum(e["negative"] for e in targets) == 24
        assert sum(e["day"] is not None for e in targets) == 30
        sets[collection] = {e[p] for e in targets for p in ("actor", "recipient")}
    assert sets["A"].isdisjoint(sets["B"])


def test_fixture_spans_and_semantics():
    for row in fixture.panel():
        text = row["text"]
        events = row["events"]
        assert bool(row["alternatives"]) == (row["state"] in ("conflict", "defer"))
        assert bool(events) == (row["state"] in ("asserted", "conflict"))
        assert bool(row["evidence"]) == (row["state"] != "missing")
        for event in events:
            v = event["verb"]
            word = text[slice(*event["span"])]
            assert word in {
                v,
                fixture.PAST.get(v),
                fixture.PART.get(v),
                "donated",
                "received",
                "dispatched",
            }
            assert event["actor"] != event["recipient"]
            assert all(event[k] in text for k in ("actor", "recipient", "item"))
            n = event["count"]
            assert str(n) in text or fixture.WORDS[n] in text
            if event["day"] not in (None, "unknown"):
                assert date.fromisoformat(event["day"]).year == 2026
        if row["state"] == "conflict":
            assert len(events) == 2
            a, b = events
            assert a["identity"] == b["identity"]
            assert a["negative"] != b["negative"] and a["owner"] != b["owner"]
        elif len(events) == 2:
            a, b = events
            assert a["identity"] != b["identity"]
            assert (a["span"] == b["span"]) == (row["family"] == "shared_predicate")
        if row["family"] == "receipt":
            e = events[0]
            assert e["verb"] == "receive"
            assert (
                text.index(e["recipient"])
                < text.index("received")
                < text.index(e["actor"])
            )
        if row["family"] == "unrelated_date":
            assert events[0]["day"] is None
