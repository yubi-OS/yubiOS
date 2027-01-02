"""Offline Q67e recount. Natural labels, synthetic facts and ledger authority stay separate."""

import json

import numpy as np
import pytest
import q67e_inference as reader
import q67e_score as score
from q67_trace import ROOT

OUT = reader.OUT


def event(actor="Anita", negative=False):
    return {
        "actor": actor,
        "recipient": "Rob",
        "verb": "send",
        "item": "books",
        "count": 2,
        "negative": negative,
    }


def test_cannot_credit_accidental_receiver_repair_or_missing_returns():
    x, y = event(), event(negative=True)
    row = {"state": "asserted", "events": [x, y]}
    m = score.metrics(row, [x, x], [y, None], [x["actor"], None])
    assert [
        m[k]
        for k in ("targets", "outputs", "missing", "extra", "hits", "opposite_sign")
    ] == [2, 2, 1, 1, 1, 1]
    assert m["receiver_hits"] == m["receiver_only"] == m["selected_lost"] == 1
    assert m["passive_hits"] == m["lost_returns"] == 1
    assert m["faithful"] == m["exact_faithful_positive"] == 0
    assert score.totals([m])["faithful_f1"] == 0


def test_silence_extras_multiplicity_and_qualifications():
    x = event()
    row = {"state": "asserted", "events": [dict(x, day="Friday")]}
    m = score.metrics(row, [x, x], [x, x], [x["actor"]] * 2)
    assert m["faithful"] == m["extra"] == m["unqualified_dated_matches"] == 1
    assert m["faithful_with_day"] == m["exact"] == m["exact_positive"] == 0
    assert score.totals([m])["faithful_f1"] == 2 / 3
    row = {"state": "uncertain", "events": [x]}
    assert score.metrics(row, [x])["unsupported_docs"] == 1
    abstained = score.metrics(row, [], [], [])
    assert abstained["exact"] == 1 and not abstained["exact_positive"]
    assert score.totals([abstained])["faithful_f1"] is None
    assert score.compare([("one", abstained, abstained)])["undefined"]


def test_no_cross_document_or_duplicate_partial_credit():
    x, y = event(), event("Meg")
    m = score.totals(
        score.metrics({"state": "asserted", "events": [a]}, [b])
        for a, b in ((x, y), (y, x))
    )
    assert m["hits"] == 0
    p = json.loads((OUT / "partial.json").read_bytes())["propositions"]
    assert p["matches"] + p["mismatches"] + p["abstentions"] == p["visible"] == 505
    assert p["scored"] + p["unmarked_emitted"] == p["emitted"]
    for f in ("direction_", "triple_", "actor_", "recipient_", "item_"):
        assert (
            sum(p[f + k] for k in ("matches", "mismatches", "abstentions"))
            == p[f + "visible"]
        )
        assert (
            sum(p[f + k] for k in ("matches", "mismatches", "unscored"))
            == p[f + "emitted"]
        )
    assert [p[k + "_matches"] for k in ("direction", "triple")] == [9, 3]


def test_stream_rejects_bad_inputs(tmp_path):
    s = tmp_path / "streams"
    s.mkdir()
    part = s / "demo-00.npz"
    with pytest.raises(ValueError, match="missing part"):
        np.savez(s / "demo-01.npz", texts=["x"], vectors=np.ones((1, 1024)))
        reader.stream("demo", tmp_path)
    (s / "demo-01.npz").unlink()
    for bad in (np.zeros((1, 1024)), np.ones((2, 1024)), np.full((1, 1024), np.nan)):
        np.savez(part, texts=["x"], vectors=bad)
        with pytest.raises(ValueError, match="malformed"):
            reader.stream("demo", tmp_path)
    np.savez(part, texts=["x", "x"], vectors=np.ones((2, 1024)))
    with pytest.raises(ValueError, match="duplicate"):
        reader.stream("demo", tmp_path)


def test_reuse_never_changes_requested_menu(monkeypatch):
    frozen = {"new": {"c": 3}, "newOld": {"b": 2}}
    monkeypatch.setattr(reader, "stream", frozen.get)
    bank = {"a": 1}
    assert reader.extend(bank, "new", ["a", "b", "c"]) == {"new": 1, "reused": 1}
    assert bank == {"a": 1, "b": 2, "c": 3}
    for bad in (["b"], ["c"], ["d", "b", "c"]):
        with pytest.raises(ValueError, match="incomplete"):
            reader.extend({}, "new", bad)
    frozen["new"]["b"] = 2
    with pytest.raises(ValueError, match="incomplete"):
        reader.extend({}, "new", ["b", "c"])


def test_decisions_and_statistics():
    trace = reader.saved()
    result = score.run(trace)
    assert result == json.loads((OUT / "results.json").read_bytes())
    summary = result["source"]["total"]
    for arm in ("bound", "guarded"):
        m = summary[arm]
        assert m["documents"] == 384 and m["targets"] == 348
        assert m["faithful"] <= m["hits"] <= m["outputs"]
        assert m["faithful"] + m["receiver_only"] == m["receiver_hits"]
        assert m["faithful"] + m["selected_lost"] == m["hits"]
        assert not result["source"]["cost"][arm + "_verified"]
    assert summary["guarded"]["hits"] <= summary["bound"]["hits"]
    assert len(result["vector"]["total"]) == 15
    for m in result["vector"]["total"].values():
        assert m["documents"] == m["outputs"] + m["unrouted"] == 64
        assert m["faithful"] <= m["hits"] <= m["offered_any"]
    for row in trace["commitments"]:
        for item in row:
            if item["guarded"]:
                assert (
                    item["bound"]
                    and item["bound"]["fields"] == item["guarded"]["fields"]
                )
    assert result["normalized_text_matches"] == 0


def test_exact_streams_and_receipts():
    reader.verify(ROOT.parents[2], OUT / "SHA256SUMS")
    assert reader.inventory() == json.loads((OUT / "streams.json").read_bytes())


def test_independent_source_recount_and_prefix_boundaries():
    """Match emitted occurrences by removal directly from each row, without the scorer."""
    data = reader.saved()
    panel = json.loads((OUT / "fallback.json").read_bytes())
    fields = ("actor", "recipient", "count", "verb", "item", "negative")
    for tag, total, dated, paid in (
        ("bound", 248, 194, 7308),
        ("guarded", 238, 185, 2568),
    ):
        hits = strict = costs = options = 0
        for row, events in zip(panel, data["commitments"], strict=True):
            remaining = row["events"][:] if row["state"] == "asserted" else []
            for item in events:
                record = data["carrier_records"][item["carrier"]]
                n = record["cost"] if tag == "guarded" else len(record["menu"])
                costs += n
                chosen = item[tag]
                if chosen is None:
                    continue
                options += 1
                index = chosen["index"]
                assert 0 <= index < n
                assert chosen["caption"] == record["menu"][index]
                if tag == "guarded":
                    assert (
                        index
                        == record["nine" if n == 9 else "wide"]["picks"]["guarded"]
                    )
                else:
                    assert (
                        len(item["bound_differences"]) == n
                        and item["bound_differences"][index] == 0
                    )
                returned = data["returns"][chosen["caption"]]["committed"]
                assert returned["fields"] == chosen["fields"]
                for pos, gold in enumerate(remaining):
                    if all(returned["fields"][k] == gold[k] for k in fields):
                        remaining.pop(pos)
                        hits += 1
                        strict += int(gold["day"] == returned["fields"].get("day"))
                        break
        assert (hits, strict, costs, options) == (total, dated, paid, total)
