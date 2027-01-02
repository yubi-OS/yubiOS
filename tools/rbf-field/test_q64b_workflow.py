"""Contracts for Q64b without any private files, model weights or network."""

from collections import Counter

import numpy as np
import pytest
import ssm
from q53_data import load
from q55b_generate import parse, phrase
from q61_events import _NonEvent
from q64b_bind import fit
from q64b_events import Bound, decode
from q64b_panel import PANELS, ROOT, accepted, dyad, rows
from q64b_run import contrasts
from q64b_score import measure, paired, predictions
from q64b_stress import panel

F = {
    "actor": "Hugo",
    "recipient": "Luca",
    "verb": "sell",
    "count": 4,
    "item": "coins",
    "negative": False,
}


def test_controlled_inventory():
    data = rows()
    assert Counter(r["type"] for r in data) == load(ROOT / "inventory.json")["counts"]
    assert len(data) == len({r["text"] for r in data}) == 1872
    groups = set()
    for fam in PANELS:
        rs = [r for r in data if r["type"] == fam]
        pairs = {dyad(r["facts"][0]) for r in rs}
        assert len(pairs) == 16 and not groups.intersection(pairs)
        groups |= pairs
        assert set(
            Counter(
                (r["before"], r["view"], r["flip"], r["facts"][0]["negative"])
                for r in rs
            ).values()
        ) == {32}
    by_text = {r["text"]: r for r in data}
    edits = list(contrasts())
    assert len(set(edits)) == 512
    for a, b in edits:
        assert by_text[a]["facts"] == by_text[b]["facts"]


def test_ambiguous_cases_held_out():
    data, overlap = panel()
    assert not overlap and len(data) == 40
    assert sum(r["type"] == "ambiguous" for r in data) == 4


def test_binding_checks_payload_and_sign():
    opts = [
        {"frame": f, "text": phrase(f, style)}
        for f, style in (
            (dict(F, negative=True), "active"),
            (F, "passive"),
            (F, "active"),
        )
    ]
    p = {"route": "event", "options": opts}
    x = np.eye(1, 1024)[0]
    keys = np.array([[1.0, 0, 0], [0, 1, 0], [0.6, 0.8, 0]])
    keys = np.pad(keys, ((0, 0), (0, 1021)))
    choice = ssm._pick(x, p, keys, Bound(F))
    assert choice["index"] == 2 and not choice["verified"]
    assert parse(choice["caption"]) == F
    with pytest.raises(_NonEvent):
        ssm._pick(x, p, keys, Bound(dict(F, item="maps")))


def test_unsupported_is_not_a_denial():
    row = {"bindings": [F], "branches": {"new": ["k"]}, "facts": [F]}
    bank = {"k": {"frames": {}, "offered": []}}
    assert measure(row, bank, "direct")["exact"] == 1
    assert predictions(row, bank, "bound") == [None]
    assert measure(row, bank, "bound")["exact"] == 0
    assert measure(row, bank, "bound")["unsupported"] == 1
    assert measure(row, bank, "bound")["negative"] == 0


def test_scope_only_does_not_require_feedback_on_a_guard():
    class Offline:
        def get(self, texts):
            raise AssertionError(texts)

    result = decode("Did Hugo sell 4 coins to Luca?", fit(), None, Offline())
    assert result["events"] == [] and not result["verified"]
    assert result["evidence"]["source_match"] is False
    assert not accepted(result["scope"])


def test_joint_exact_requires_correct_order():
    g = dict(F, negative=True)
    r = {"facts": [F, g], "bindings": [g, F], "branches": {"new": ["a", "b"]}}
    bank = {k: {"frames": {}, "offered": [g, F]} for k in "ab"}
    assert measure(r, bank, "bound")["exact"] == 0
    assert measure(r, bank, "direct")["exact"] == 0


@pytest.mark.parametrize("kind", ["empty", "partial"])
def test_unbalanced_blocks_rejected(kind):
    with pytest.raises(ValueError):
        paired([] if kind == "empty" else [{"block": 1}], lambda r: 0, lambda r: 1)


def test_mandatory_private_checkpoint(tmp_path, monkeypatch):
    # Missing and altered polarity files fail before any inference is attempted.
    import q64b_sign

    monkeypatch.setattr(q64b_sign.Router, "__init__", lambda self, folder: None)
    with pytest.raises(FileNotFoundError):
        q64b_sign.SignRouter(tmp_path)
    (tmp_path / "q64b-sign.json").write_text("{}")
    with pytest.raises(ValueError, match="private"):
        q64b_sign.SignRouter(tmp_path)
