"""Regression tests for the outcome-blind width diagnostic."""

import numpy as np
import pytest
from q53_data import load
from q66_width_audit import TRIAL, audit, route, verb_gap


def test_gap_ignores_origin_and_other_candidates():
    data = np.zeros((3, 9))
    data[:, 0] = [-0.2, 0.4, 0]
    data[:, 6] = [0.1, 0.2, 0]
    shifted = data + np.array([[0.2], [-0.17], [0.26]])
    shifted[:, [1, 2, 3, 4, 5, 7, 8]] = 1
    assert verb_gap(data).tolist() == [-0.3, 0.2, 0]
    assert np.array_equal(verb_gap(data), verb_gap(shifted))


@pytest.mark.parametrize(
    "a", [np.zeros((2, 29)), np.zeros((2, 8)), np.full((2, 9), np.nan)]
)
def test_no_wide_or_invalid_input(a):
    with pytest.raises(ValueError, match="nine"):
        verb_gap(a)


def test_disjoint_calibration_ignores_all_shared_people_and_ties():
    pairs = ["AB", "BA", "BC", "DA", "EF", "GH", "IJ", "KL", "MN"]
    gaps = [0.15, -0.20, 0.001, 0.002, 0.1, 0.2, 0.3, 0.4, 0.5]
    action, folds = route(gaps, pairs)
    assert action[:2].tolist() == [True, False]
    assert folds[0] == {"pair": ["A", "B"], "rows": 5, "cut": 0.2}
    gaps[2:4] = [0.81, 0.82]
    assert route(gaps, pairs)[1][0] == folds[0]


def test_invalid_or_leaking_calibration_fails():
    with pytest.raises(ValueError, match="disjoint"):
        route([0.1, 0.2], ["AB", "CA"])
    with pytest.raises(ValueError, match="one finite"):
        route([[0.1, 1], [0.2, 0]], ["AB", "CD"])


def test_replay_and_distinct_sets():
    r = audit()
    assert r == load(TRIAL.parent / "width-audit.json")
    c = r["q66c"]
    assert c["direct"]["recovered_new"] == c["nine_losses_by_wrong_field"]["verb"] == 46
    assert c["recovered_new_with_only_verb_wrong_at_nine"] == 43
    assert c["delivered"]["select_vs_nine"]["losses_by_field"] == {"verb": 65}
    for key, expected in [("q66c", [4027, 3986, 3947]), ("q66b", [2044, 2134, 2173])]:
        d = r[key]
        assert [
            d["metrics"][arm]["delivered"] for arm in ("nine", "select", "wide")
        ] == expected
        assert len(set(d["expanded_indices"])) == d["metrics"]["select"]["expansions"]
        assert d["metrics"]["select"]["slots"] == 9 * d["rows"] + 20 * len(
            d["expanded_indices"]
        )
        assert len(d["folds"]) == 64
