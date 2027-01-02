"""Frozen shortlist controls, including open-vocabulary route failures."""

import numpy as np
import pytest
from q66c_predicate import RESULT, audit, features, fit, load, override


def test_relative_evidence_is_independent_of_reference():
    f = {"actor": "A", "item": "posters", "count": 3, "negative": True}
    d = np.arange(29) / 100
    np.testing.assert_equal(features(f, f, 6, 10, d), features(f, f, 6, 10, d - 0.1))
    with pytest.raises(ValueError, match="mixed"):
        features(f, dict(f, count=4), 6, 10, d)
    with pytest.raises(ValueError, match="shortlist"):
        features(f, f, 6, 10, d[:9])


def test_hard_teacher_weight_is_applied_only_in_fitting():
    x = np.zeros((5, 11))
    y = [1, 1, 1, 0, 0]
    assert override(fit(x, y, False), x[0])
    assert not override(fit(x, y, True), x[0])
    assert not override(fit(x[:4], [1, 1, 0, 0], False), x[0])
    with pytest.raises(ValueError):
        fit(x, [0] * 5, True)


def test_public_predicate_replay():
    r = audit()
    assert r == load(RESULT)
    assert r["routed"] == 5272
    rows = r["arms"]
    assert rows["teacher"]["returned"] == 3947
    assert rows["prefix"]["returned"] == 4027
    for row in rows.values():
        assert (
            row["returned"] == 3947 + row["paired"]["repairs"] - row["paired"]["losses"]
        )
        assert row["groups"]["probe_verbs"] == [32, 32, 0]
        assert row["groups"]["positive"][0] + row["groups"]["denied"][0] == 5120
        assert row["groups"]["reversed"][0] + row["groups"]["forward"][0] == 5120
    assert rows["margin"] == rows["focal"]
