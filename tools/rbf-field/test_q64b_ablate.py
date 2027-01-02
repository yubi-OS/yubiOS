"""Q64b sign ablation contracts. Only synthetic values and archived metadata."""

from types import SimpleNamespace

import numpy as np
import pytest
import q64b_ablate as ab
from q55b_generate import phrase
from q64b_sign import RIDGE


def test_unpaired_only_augments_second_model():
    x = np.array([[-1.0, 0.0], [1.0, 0.0], [0.5, 1.0]])
    y = np.array([-1.0, 1.0, -1.0])
    parent = SimpleNamespace(axis=None, bias=None)
    a, b = ab._unpaired(parent, x, y, 2)
    np.testing.assert_allclose(a.axis, [2 / (2 + RIDGE), 0])
    assert a.bias == 0
    assert b.axis[1] < 0 and b.bias < 0
    assert parent.axis is parent.bias is None


def test_archive_integrity(monkeypatch):
    monkeypatch.setattr(ab, "SignRouter", lambda _: None)
    monkeypatch.setattr(ab, "stream", lambda *_: ({}, {}))
    with pytest.raises(ValueError, match="changed historical"):
        ab.controls(None, None)


def test_preserve_q64_choice_and_near_match():
    assert ab.ARMS.index("q64") == 4
    f = {
        "actor": "Aria",
        "recipient": "Hugo",
        "item": "books",
        "count": 5,
        "verb": "sell",
        "negative": False,
    }
    captions = [phrase(dict(f, verb="give")), phrase(f), phrase(dict(f, negative=True))]
    x = np.eye(4, 1024)
    bank = dict(zip(captions, x[:3], strict=True))
    models = []
    for sign in (1.0, -1.0):
        router = ab.SignRouter.__new__(ab.SignRouter)
        router.axis, router.bias = np.zeros(1024), sign
        models.append(router)
    args = ([0, 0, 0, 0, 1, 0], [0, 1, 2] + [0] * 26, captions, bank)
    assert ab._pick(models, x[3], *args) == [2, 1]
    assert ab._pick(models, x[1], *args) == [1, 1]
    assert ab._pick(models, x[0], [], [], [], {}) == []
    with pytest.raises(ValueError):
        ab._pick(models, x[3], [], *args[1:])
