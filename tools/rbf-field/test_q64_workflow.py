"""Source and vector contracts. Tests need no remote weights or encoder."""

from collections import Counter
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
import ssm
from q53_data import load
from q55b_generate import parse, phrase
from q61_run import Frozen
from q64_events import readback
from q64_panel import ROOT, generate, models, spans
from q64_reader import Router, estimate, fit_gate
from q64_run import chart, passive
from q64_score import evaluate

F = {
    "actor": "Aria",
    "recipient": "Hugo",
    "verb": "lend",
    "negative": False,
    "count": 4,
    "item": "books",
}


def test_strict_panel():
    rows = list(generate())
    assert len({r["text"] for r in rows}) == 1672
    assert Counter(r["type"] for r in rows) == {
        "dispatch": 768,
        "minutes": 768,
        "empty": 12,
        "single": 40,
        "dual": 12,
        "open": 8,
        "literal": 64,
    }
    for r in rows:
        if r["type"] != "open":
            assert [parse(phrase(f)) for f in r["facts"]] == r["facts"]


def test_gates_preserve_equalities():
    model = load(ROOT / "router.json")
    assert model["gates"]["verb"]["rows"] == 725
    assert model["gates"]["actor"]["rows"] == 166
    gate = fit_gate([(np.zeros(2), 1), (np.zeros(2), -1)])
    assert estimate(np.zeros(2), gate) == 0


def test_switch_gain_not_probability():
    gate = fit_gate([(np.array([x]), x) for x in (-1, 1)])
    assert estimate(np.array([-1.0]), gate) < 0 < estimate(np.array([1.0]), gate)


@pytest.mark.parametrize("value", [0, 1, -1])
def test_recombine_inside_fixed_menu(value, monkeypatch):
    p = Router.__new__(Router)

    def expert(f):
        return SimpleNamespace(select=Mock(return_value={"frame": f}))

    p.original = expert(F)
    swapped = dict(F, actor="Hugo", recipient="Aria", verb="sell", negative=True)
    p.wide = expert(swapped)
    monkeypatch.setattr("q64_reader.features", lambda *args: np.zeros(1))
    p.gates = {
        k: fit_gate([(np.zeros(1), v)]) for k, v in (("actor", value), ("verb", -value))
    }
    frames = [
        F,
        swapped,
        dict(F, verb="sell"),
        dict(swapped, verb="lend", negative=False),
    ] + [F] * 25
    opts = [{"text": phrase(f), "frame": f} for f in frames]
    x = np.ones(1024)
    got = p.select(x, {"route": "event", "options": opts}, np.stack([x] * len(opts)))
    assert got["index"] == {1: 3, -1: 2, 0: 0}[value]
    assert not got["verified"] and not got["frame"]["negative"]
    assert got["frame"] == parse(got["caption"])


def test_reference_identity():
    for f in (F, dict(F, actor="Hugo", recipient="Aria", count=2, negative=True)):
        emitted, left, right = passive(f)
        assert parse(emitted) == f
        assert parse(left)["count"] != f["count"]
        assert parse(left)["actor"] == "Aria" and parse(right)["actor"] == "Hugo"
        cache = Frozen(
            {left: np.array([1, 0]), right: np.array([0, 1]), emitted: np.array([1, 0])}
        )
        got = readback(f, cache)
        assert got["actor"] == "Aria" and not got["verified"]


def test_diagnostic_order():
    refs = list(chart(["Aria", "Hugo"]))
    assert len(set(refs)) == 16
    for i, t in enumerate(refs):
        assert ("Aria sent" in t or "by Aria." in t) == (i & 4 == 0)


def test_empty_not_dual():
    bank = {"k": {"frames": {"q64": F}, "offered": [F]}}
    row = {"facts": [F, F], "branches": {"whole": ["k"]}}
    assert evaluate(row, bank, "whole", "q64")["exact"] == 0
    row["facts"] = []
    assert evaluate(row, bank, "whole", "q64")["false_alarm"] == 1


def test_no_oracle_and_missing():
    row = {"facts": [F], "branches": {"whole": ["k"]}}
    bank = {"k": {"frames": {}, "offered": []}}
    r = evaluate(row, bank, "whole", "q64")
    assert r["n"] == r["queries"] == 1
    assert r["feedback"] == r["exact"] == r["direction"] == r["offered"] == 0


def test_scope_and_missing_evidence():
    trained = models()
    assert not spans("Is it true that Aria lent 4 books to Hugo?", trained)["accepted"]
    body = "Aria lent 4 books to Hugo."
    assert spans(body, trained)["accepted"] == [[0, len(body) - 1]]
    with pytest.raises(ValueError):
        spans(" ", trained)


def test_automatic_default_stays(monkeypatch, tmp_path):
    import q56_select

    monkeypatch.setattr(q56_select, "Selector", lambda _: "original")
    assert ssm._selector("auto", tmp_path) is None
    (tmp_path / "direction.npz").touch()
    assert ssm._selector("auto", tmp_path) == "original"
    monkeypatch.setattr("q64_reader.Router", lambda _: "combined")
    assert ssm._selector("q64", tmp_path) == "combined"
