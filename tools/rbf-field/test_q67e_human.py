"""The external tests use local, independently obtained archives. CI pins the audit."""

import json

import pytest
import q67e_human as h
from q67_trace import ROOT


def test_frozen_baseline_and_aggregate_accounting():
    h.verify(ROOT.parents[2], h.OUT / "reader.sha256")
    outcome = json.loads((h.OUT / "human.json").read_text())
    studies = [outcome[k] for k in ("propbank", "famus", *h.STORIES)]
    assert sum(x["intake"]["documents"] for x in studies) == 1822
    assert sum(x["intake"]["eligible"] for x in studies) == 1690
    for s in studies:
        r = s["intake"]
        assert r["documents"] == r["eligible"] + r["overlength"] + r["empty"]
        assert r["closed_no_event"] == r["eligible"]
        assert (
            r["accepted"]
            == r["pending"]
            == r["source_fit_text_overlap"]
            == r["window_accepted"]
            == 0
        )
    pb = outcome["propbank"]["direct"]["targets"]
    assert [
        pb[k]
        for k in (
            "gold_records",
            "traced_trigger",
            "visible_directions",
            "direction_hits",
        )
    ] == [238, 151, 68, 0]


def test_receipt_scope_anchors_and_abstention():
    tok = [["test", "1", "0", "sent", "send", "VBD", "*", "_", "sent", "sent"]]
    pred = {
        "scope": "asserted",
        "frame": {"negative": True, "verb": "send"},
        "span": [0, 4],
    }
    assert h.scope([tok], [[pred]])["marked_denied"] == 1
    for trace in [
        [],
        [dict(pred, scope="defer")],
        [dict(pred, span=[0, 3])],
        [dict(pred, frame={"negative": True, "verb": "lend"})],
    ]:
        assert h.scope([tok], [trace])["marked_denied"] == 0


def test_window_no_discard():
    s = "One group. " * 647
    pieces = list(h.segments(s))
    assert "".join(t for _, t in pieces) == s
    assert all(0 < len(t) <= 4096 and t == s[i : i + len(t)] for i, t in pieces)
    with pytest.raises(ValueError, match="no legal"):
        list(h.segments("a" * 4097))


def test_pending_never_opens_external_connection(monkeypatch):
    def request(text, model, gen, cache, **kwargs):
        assert gen is None
        cache.get(["synthetic"])

    monkeypatch.setattr(h.q65_events, "decode", request)
    pred = [{"scope": "asserted", "frame": {"negative": False}, "span": [0, 4]}]
    monkeypatch.setattr(h.q65e_source, "infer", lambda *args: pred)
    assert h.read_one(None, "synthetic") == (pred, True)


def test_corrupt_manifest_rejected(tmp_path):
    (tmp_path / "raw").write_text("changed")
    (tmp_path / "hash").write_text("0" * 64 + "  raw\n")
    with pytest.raises(ValueError, match="input drift"):
        h.verify(tmp_path, tmp_path / "hash")
