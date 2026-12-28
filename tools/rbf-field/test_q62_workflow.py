"""Regression checks for separation of source status and semantic ranking."""

from types import SimpleNamespace

import numpy as np
import pytest
from q55_frames import PEOPLE
from q55b_generate import phrase
from q60_acquire import expand
from q62_events import decode_scoped, summarize
from q62_panel import reports, vector_rows
from q62_reference import references
from q62_score import contrast
from q62_selector import Reader, paired


def event(negative=False):
    return {
        "actor": "Aria",
        "recipient": "Kai",
        "count": 4,
        "item": "tickets",
        "verb": "lend",
        "negative": negative,
    }


def menu():
    f = event()
    forms = [
        (f, "active", False),
        (f, "passive", False),
        (f, "dative", False),
        (f, "recipient", False),
        (f, "active", True),
        (dict(f, actor="Kai", recipient="Aria"), "active", False),
        (dict(f, verb="give"), "active", False),
        (event(True), "active", False),
        (f, "dative", True),
    ]
    return {
        "route": "event",
        "options": [{"frame": g, "text": phrase(g, s, n)} for g, s, n in forms],
    }


def model(tmp_path):
    np.savez(
        tmp_path / "direction.npz",
        mean=np.zeros(1024),
        voice=np.zeros(1024),
        axes=np.zeros((2, 1024, 16)),
        offset=0.0,
        people=PEOPLE,
    )
    np.savez(
        tmp_path / "q62.npz",
        matched=np.zeros((2, 1024, 16)),
        center=np.zeros(1024),
        style=np.zeros((1024, 4)),
        centers=np.zeros((4, 1024)),
        axes=np.zeros((4, 1024, 16)),
        field=np.zeros((1024, 7)),
        offset=np.array([0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0]),
    )
    return Reader(tmp_path)


def test_full_menu_cannot_change_membership(tmp_path):
    m = model(tmp_path)
    g = expand(menu())
    row = np.eye(1, 1024)[0]
    v = np.roll(np.eye(13, 1024), 1, axis=1)
    base = m.matched().select(row, g, v)
    q = m.select(row, g, v)
    assert base["frame"] == event()
    assert q["frame"] == dict(event(True), verb="give")
    assert q["frame"] == g["options"][q["index"]]["frame"]
    assert not q["verified"]
    assert m.select(row, menu(), v[:9])["index"] == 6
    v[0] = row
    assert m.select(row, g, v)["index"] == 0
    with pytest.raises(ValueError):
        m.select(row, menu(), v)
    with pytest.raises(ValueError):
        m.select(np.zeros(1024), g, v)


def test_pair_penalty():
    x = np.arange(12, dtype=float).reshape(4, 3)
    y = np.array([1, -1, -1, 1.0])[:, None]
    d = (x[::2] - x[1::2]) / 2
    fit = paired(x, y, 0.1)
    assert np.allclose(
        (x.T @ x + 2 * d.T @ d + 0.1 * np.eye(3)) @ fit, x.T @ y + 2 * d.T @ y[::2]
    )
    with pytest.raises(ValueError):
        paired(x, np.ones_like(y), 0.1)


def test_partitions():
    first = {"scope": "asserted", "frame": event()}
    second = dict(first, frame=event(True))
    assert summarize([first, second], "same")["same_event_check"] == "polarity-conflict"
    for kind in ("hypothetical", "reported", "planned", "questioned", "unknown"):
        r = summarize([first, dict(second, scope=kind)], "same")
        assert r["asserted_indices"] == [0] and r["same_event_check"] == "unresolved"
    assert len(summarize([first, second], "unknown")["possible_partitions"]) == 2
    assert summarize([first, second], "distinct")["same_event_check"] == "unresolved"
    with pytest.raises(ValueError):
        summarize([first], "same")


def test_no_spurious_verification_or_read(monkeypatch):
    blank = SimpleNamespace()
    monkeypatch.setattr(
        "q62_events.infer", lambda *_: {"identity": "none", "mentions": []}
    )
    r = decode_scoped("empty", None, blank, blank, blank)
    assert not r["verified"] and r["mentions"] == []
    monkeypatch.setattr(
        "q62_events.infer",
        lambda *_: {
            "identity": "none",
            "mentions": [{"span": [0, 5], "scope": "reported"}],
        },
    )
    gen = SimpleNamespace(propose=lambda _: {"route": "caption"})
    cache = SimpleNamespace(get=lambda names: {s: None for s in names})
    r = decode_scoped("empty", None, gen, cache, blank)
    assert r["mentions"][0]["index"] is None and not r["asserted_indices"]


def test_disjoint_and_fresh():
    panel = list(vector_rows())
    rows = list(reports())
    assert len({r["text"] for r in panel + rows}) == 3744

    def pairs(records):
        return {
            frozenset((r["gold"]["actor"], r["gold"]["recipient"])) for r in records
        }

    assert len(pairs(panel)) == 32
    assert not pairs(panel) & pairs(references())
    assert all(
        r["text"][m["span"][0] : m["span"][1]].strip()
        for r in rows
        for m in r["mentions"]
    )


def test_tied_comparison():
    d = contrast([0] * 1024)
    assert d["ci_pp"] == [0, 0] and d["p"] == 1
