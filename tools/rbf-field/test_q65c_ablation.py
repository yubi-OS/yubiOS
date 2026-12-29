"""Synthetic controls for Q65c's post-seal diagnostic. No trial text or keys."""

import json
import shutil

import numpy as np
import pytest
import q65_reader as base
import q65c_ablation as q
from q53_data import load, sha
from test_q65_reader import menu


@pytest.fixture
def weights(tmp_path):
    for path in (
        base.ROOT.parent / "weights/direction.npz",
        base.CHECKPOINT.parent / "q64b-sign.json",
        base.ROOT.parent / "q65/q65.npz",
    ):
        shutil.copyfile(path, tmp_path / path.name)
    return tmp_path


@pytest.mark.parametrize("mass", [0.49, 0.5, 0.9])
def test_full_reconstruction_matches_live_reader(weights, mass):
    reader = q.Reader(weights)
    reader.fields[:, 40:] = 0
    reader.intercept[40:] = mass, 0, 0, 0, 0, 0
    opts = menu(29)["options"]
    frames = [o["frame"] for o in opts]
    rng = np.random.default_rng(105)
    for _ in range(4):
        x = rng.normal(size=1024)
        keys = rng.normal(size=(29, 1024))
        variants = q._variants(reader, x, frames, keys)
        for w in q.WIDTHS:
            got = reader.select(x, {"route": "event", "options": opts[:w]}, keys[:w])
            assert variants[w]["full"] == got["index"]
            assert all(0 <= i < w for i in variants[w].values())
            if w == 29 or mass < 0.5:
                assert variants[w]["no_cap"] == variants[w]["full"]
        anchored = q._variants(reader, keys[5], frames, keys)
        assert all(set(v.values()) == {5} for v in anchored.values())


def test_denominator_order_and_caption_changes():
    frames = [o["frame"] for o in menu(29)["options"]]
    picks = dict(zip(q.MODES, [0, 1, 5, 7], strict=True))
    group = {}
    q._count(group, picks, frames, frames[0])
    q._count(group, None, [], frames[0])
    assert group["full"] == {
        "n": 2,
        "changes": 0,
        "complete": 1,
        "sign": 1,
        "verb": 1,
        "direction": 1,
    }
    assert group["no_midpoint"] == dict(group["full"], changes=1)
    assert group["no_cap"] == dict(group["full"], changes=1, complete=0, direction=0)
    assert group["q65_verbs"] == dict(group["full"], changes=1, complete=0, sign=0)


def test_run_checks_unscored_spans_and_saves_only_aggregates(weights, monkeypatch):
    opts = menu(29)["options"]
    frames = [o["frame"] for o in opts]
    captions = [o["text"] for o in opts]
    keys = dict(zip(captions, np.eye(29, 1024), strict=True))
    rows = [
        {"text": "a", "type": "request", "view": "cue", "facts": [frames[0]]},
        {"text": "b", "type": "agenda", "view": "neutral", "facts": [frames[0]]},
        {"text": "c", "type": "agenda", "view": "clean", "facts": [frames[0]]},
        {"text": "d", "type": "request", "view": "clean", "facts": [frames[0]]},
        {"text": "e", "type": "single", "facts": [frames[0]]},
    ]
    data = {t: keys[captions[0]] for t in "abcdef"}
    menus = {q.digest(t): list(range(29)) if t != "e" else [] for t in data}
    bank = {k: {"offered": frames if offer else []} for k, offer in menus.items()}
    picks = {k: [0] * len(q.Q65C.arms) if offer else [] for k, offer in menus.items()}
    receipts = {"source0": ["a", "b"]}
    files = {
        "menu": menus,
        "captions": captions,
        "picks": picks,
        "choices": {"keys": {}, "model": sha(weights / "q65.npz")},
        "lists": {
            "source": q.digest(json.dumps(receipts, sort_keys=True)),
            "q64b": sha(weights / "q64b-sign.json"),
        },
    }
    monkeypatch.setattr(q, "record", lambda folder, trial: (rows, bank))
    monkeypatch.setattr(q, "inputs", lambda folder, weights, trial: (data, receipts))
    monkeypatch.setattr(q, "frozen", lambda folder, name, trial: files[name])
    monkeypatch.setattr(q, "stream", lambda folder, name: (keys, {}))
    # The unscored span is still subject to exact index equality. Key 1
    # expresses the same fact as key 0, so a frame check alone would miss it.
    span = picks[q.digest("f")]
    span[-1] = 1
    output = weights / "ablation.json"
    with pytest.raises(ValueError, match="index drift"):
        q.run(weights, weights)
    assert not output.exists()
    span[-1] = 0
    result = q.run(weights, weights)
    assert result == load(output)
    for width in ("9", "29"):
        assert set(result[width]) == {"request", "agenda", "clean", "single"}
        assert result[width]["clean"]["full"]["complete"] == 2
        assert result[width]["single"]["full"]["complete"] == 0
        assert result[width]["single"]["full"]["n"] == 1
    assert all(k not in output.read_text() for k in picks)
