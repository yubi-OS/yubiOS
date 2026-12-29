"""Check held-out sender inference and ranking independently of the panels."""

import numpy as np
import pytest
import q65d_role_probe as probe


def test_role_ridge_odd_symmetry():
    x = np.array([[2.0, 1.0, 0.0], [-2.0, 1.0, 0.0], [3.0, -1.0, 0.0]])
    y = np.array([1.0, -1.0, 1.0])
    w = probe.train(zip(x, y, strict=True))
    np.testing.assert_allclose(w, probe.train(zip(-x, -y, strict=True)))
    np.testing.assert_allclose(w, -probe.train(zip(-x, y, strict=True)))
    assert w[2] == 0 and w[0] > 0


def test_rank_within_sender():
    scores = np.array([2.0, 4.0, 3.0, -1.0])
    actor = np.array([True, False, True, False])
    assert probe.restrict(scores, actor, True) == 2
    assert probe.restrict(scores, actor, False) == 1
    with pytest.raises(ValueError):
        probe.summarize("agenda", [], 29)


def test_unseen_study_and_pair(monkeypatch):
    first = {"actor": "A", "recipient": "B"}
    second = {"actor": "B", "recipient": "A"}

    def row(index, pair, width=9, group="agenda"):
        return (
            group,
            0,
            first,
            width,
            (
                pair,
                np.array([index]),
                1,
                np.array([1.0, 2.0]),
                np.array([True, False]),
                [first, second],
                False,
                second,
                {"stock": first},
            ),
        )

    held = [row(100, "AB")]
    other = [row(3, "AB"), row(1, "CD"), row(2, "CD", 29), row(4, "EF", group="single")]

    def train(data):
        assert len(data) == 1 and data[0][0][0] == 1
        return np.array([1.0])

    monkeypatch.setattr(probe, "train", train)
    monkeypatch.setattr(probe, "summarize", lambda g, r, n: r)
    hits = probe.holdout([held, other], 0, 9)["agenda"][0][2]
    assert hits["dual"] == second
    assert hits["learned"] == hits["stock_sender"] == first
