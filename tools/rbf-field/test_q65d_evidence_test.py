"""Synthetic negatives, denominators, passive drift and evidence replay."""

from types import SimpleNamespace

import numpy as np
import pytest
import q65d_evidence_test as ev
from q55b_generate import phrase

FACT = {
    "actor": "Iris",
    "recipient": "Hugo",
    "verb": "lend",
    "count": 2,
    "item": "maps",
    "negative": False,
}


def _row(i, verb, negative):
    return {
        "uncertain": f"u-{i}",
        "asserted": f"a-{i}",
        "unrelated": f"x-{i}",
        "fact": dict(FACT, verb=verb, negative=negative),
    }


def test_silent_reader_and_unsupported_slots_are_not_successes():
    row = _row(0, "lend", False)
    silent = {row[k]: [] for k in ev.TRIPLE}
    stats = ev._stats([row], silent, ev.TRIPLE)
    assert stats["complete"] == 0 and stats["uncertain"]["exact"] == 1
    mixed = {"u-0": [None], "a-0": [FACT], "x-0": [FACT, FACT]}
    result = ev._stats([row], mixed, ev.TRIPLE)
    assert result["complete"] == 0 and result["asserted"]["exact"] == 1
    assert result["uncertain"] == {
        "exact": 0,
        "emitted": 0,
        "unsupported": 1,
        "false_alarm": 0,
    }
    assert result["unrelated"] == {
        "exact": 0,
        "emitted": 2,
        "unsupported": 0,
        "false_alarm": 1,
    }


def test_exact_signed_claim_and_its_two_own_controls():
    rows = [_row(i, "lend", bool(i)) for i in (0, 1)]
    pred = {
        "a-0": [FACT],
        "u-0": [FACT],
        "x-0": [],
        "a-1": [FACT],
        "u-1": [],
        "x-1": [],
    }
    got = ev._split(rows, pred, ev.TRIPLE)
    assert got["all"]["complete"] == 0
    assert got["negative"]["asserted"]["exact"] == 0
    pred["a-1"] = [dict(FACT, negative=True)]
    assert ev._stats(rows, pred, ev.TRIPLE)["complete"] == 1


def _table(n=48):
    return {
        "n": n,
        "complete": 0,
        "uncertain": {"false_alarm": 0},
        "unrelated": {"false_alarm": 0},
    }


def test_each_gate_is_necessary():
    results = {
        s: {stage: {"all": _table()} for stage in ("direct", "bound", "passive")}
        for s in ("q65c", "q65d")
    }
    assert not all(ev.gates(results).values())
    for stage in ("direct", "bound"):
        results["q65d"][stage]["all"]["complete"] = 1
    assert all(ev.gates(results).values())
    for stage in ("direct", "bound"):
        for key in ("unrelated", "uncertain"):
            results["q65d"][stage]["all"][key]["false_alarm"] = 1
            assert not all(ev.gates(results).values())
            results["q65d"][stage]["all"][key]["false_alarm"] = 0
    results["q65c"]["direct"]["all"]["n"] = 47
    with pytest.raises(ValueError, match="triplets"):
        ev.gates(results)


def test_binding_only_uses_own_span_and_reader_has_no_partners(tmp_path, monkeypatch):
    rows = [
        _row(i, verb, neg)
        for i, (verb, neg) in enumerate(
            (v, s) for v in ev.PAST for s in (True, False) for _ in range(4)
        )
    ]
    by_text = {r["asserted"]: r["fact"] for r in rows}

    def infer(_model, text):
        if text not in by_text:
            return []
        return [{"span": [0, len(text)], "scope": "asserted", "frame": by_text[text]}]

    readers = {
        "q65c": SimpleNamespace(fit=object, infer=lambda model, text: []),
        "q65d": SimpleNamespace(fit=object, infer=infer),
    }
    monkeypatch.setattr(ev, "READERS", readers)
    monkeypatch.setattr(ev, "Generator", lambda weights: None)
    monkeypatch.setattr(ev, "AllVerbs", lambda gen: None)
    calls = []

    def menu(_gen, x):
        i = int(x[0]) - 1
        calls.append(i)
        return [phrase(rows[i if i != 0 else 47]["fact"])]

    monkeypatch.setattr(ev, "menu", menu)
    monkeypatch.setattr(ev, "readback", lambda f, cache: {"actor": f["recipient"]})
    ev.save(tmp_path / "attribution.json", rows[:24])
    ev.save(tmp_path / "warrants.json", [{k: r[k] for k in ev.TRIPLE} for r in rows])
    assert ev.prepare(tmp_path) == 48
    texts = ev.load(tmp_path / "wspan0.json")
    position = {ev.carrier(t, 0, len(t)): i + 1 for i, t in enumerate(by_text)}
    x = np.zeros((48, 1024), dtype="<f4")
    x[:, 0] = [position[t] for t in texts]
    x.tofile(tmp_path / "wspan0.f32")
    count = ev.feedback(tmp_path, None)
    assert count == len(ev.load(tmp_path / "wreturn0.json")) > 0
    np.ones((count, 1024), dtype="<f4").tofile(tmp_path / "wreturn0.f32")
    ev.save(tmp_path / "warrants.json", rows)
    report = ev.run(tmp_path, None)
    assert report["passed"]
    assert report["fresh"]["q65d"]["direct"]["all"]["complete"] == 48
    assert report["fresh"]["q65d"]["bound"]["all"]["complete"] == 47
    assert report["fresh"]["q65d"]["passive"]["all"]["complete"] == 0
    assert report["development_direct"]["q65d"]["all"]["complete"] == 24
    assert ev.load(tmp_path / "warrants-results.json") == report
    assert len(calls) == 96
    with pytest.raises(ValueError, match="batch mismatch"):
        ev._checked(tmp_path, "wspan", texts[:-1])


def test_invalid_span_and_duplicate_reports(monkeypatch):
    bad = SimpleNamespace(
        fit=object,
        infer=lambda model, text: [
            {"span": [0, len(text) + 1], "scope": "asserted", "frame": FACT}
        ],
    )
    monkeypatch.setattr(ev, "READERS", {"bad": bad})
    row = _row(0, "lend", False)
    with pytest.raises(ValueError, match="offsets"):
        ev._read([row], ev.TRIPLE)
    with pytest.raises(ValueError, match="duplicate"):
        ev._read([row, row], ev.TRIPLE)
