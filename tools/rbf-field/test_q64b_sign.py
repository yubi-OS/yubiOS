"""Historical fit and frozen-menu polarity invariants."""

import numpy as np
import pytest
import q64b_sign as sign
from q53_data import load, sha
from q55b_generate import parse, phrase


@pytest.fixture()
def signed():
    router = sign.SignRouter.__new__(sign.SignRouter)
    row = np.zeros(1024)
    row[77] = 1
    router.axis, router.bias = row, 0.0
    keys = np.eye(29, 1024)
    f = {
        "actor": "June",
        "recipient": "Aria",
        "verb": "show",
        "item": "stamps",
        "count": 4,
        "negative": False,
    }
    frames = [f, dict(f, negative=True)] + [dict(f, verb="give", negative=True)] * 27
    opts = [{"frame": g, "text": phrase(g)} for g in frames]
    return (
        router,
        row,
        {"route": "event", "options": opts},
        keys,
        {"index": 0, "route": "event", "frame": f, "caption": phrase(f)},
    )


def test_fit_hashes_and_shape():
    model = load(sign.CHECKPOINT)
    assert (model["reports"], model["contrasts"]) == (1536, 512)
    assert model["lists"] == sha(sign.ROOT / "lists.json")
    assert model["edits"] == sha(sign.ROOT / "edit.json")
    assert model["labels"] == load(sign.ROOT / "labels.json")["rows"]
    assert model["coordinates"] == 1024 and len(model["sha256"]) == 64
    assert "axis" not in model and "bias" not in model


def test_contrast_reduces_background_response():
    x = np.array([[1.0, 1.0], [-1.0, -1.0]])
    y = np.array([1.0, -1.0])
    baseline, _ = sign.solve(x, y, np.empty((0, 2)))
    axis, intercept = sign.solve(x + 2, y, np.array([[0.0, 2.0]]))
    assert 0 < axis[1] < baseline[1]
    np.testing.assert_allclose((x + 2) @ axis + intercept, x @ axis)


def test_bad_archive(monkeypatch):
    monkeypatch.setattr(sign, "stream", lambda *args: ({}, {}))
    with pytest.raises(ValueError, match="changed Q64 observations"):
        sign.fit(".")


@pytest.mark.parametrize("scale", [1.0, 7.0, -1.0])
def test_signed_transfer(signed, monkeypatch, scale):
    router, row, menu, keys, old = signed
    monkeypatch.setattr(sign.Router, "select", lambda *args: old)
    got = router.select(row * scale, menu, keys)
    assert (
        got["frame"] == dict(old["frame"], negative=scale > 0) == parse(got["caption"])
    )
    assert got["index"] == int(scale > 0)
    assert got["sign_margin"] == np.sign(scale)
    assert got["selector"] == "q64b" and not got["verified"]
    assert "selector" not in old and not old["frame"]["negative"]


def test_preserve_exact_and_tie(signed):
    router, row, menu, keys, old = signed
    keys[0] = row
    assert router.change(row, menu, keys, old)["index"] == 0
    router.bias = -1
    got = router.change(row, menu, -keys, old)
    assert got["index"] == 0 and got["reason"] == "sign-tie"


def test_invalid_selection(signed):
    router, row, menu, keys, old = signed
    with pytest.raises(ValueError):
        router.change(np.stack([row, row]), menu, keys, old)
    with pytest.raises(ValueError):
        router.change(row, menu, keys, dict(old, index=1))
    with pytest.raises(ValueError):
        router.change(row, menu, keys[:-1], old)
    menu["options"][1] = menu["options"][0]
    with pytest.raises(ValueError, match="incomplete polarity menu"):
        router.change(row, menu, keys, old)


def test_non_event_untouched(signed):
    router, row, _, keys, _ = signed
    original = {"index": 0, "route": "other", "frame": None}
    assert router.change(row, {"route": "other"}, keys, original) == dict(
        original, selector="q64b", verified=False
    )
