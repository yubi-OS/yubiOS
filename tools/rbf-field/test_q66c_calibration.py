"""Public checks for the Q66c retrospective calibration screen."""

import numpy as np
import pytest
from q53_data import load
from q66c_calibration import RESULT, TRIAL, evaluate, measure, screen, split, upper
from scipy.stats import binom


def test_exact_upper_inverts_the_binomial_and_accounts_for_multiplicity():
    tail = 0.05 / 8
    assert upper(0, 32, tail) == pytest.approx(1 - tail ** (1 / 32))
    assert upper(0, 32, tail) > upper(0, 32, 0.05)
    assert upper(32, 32, tail) == 1
    assert binom.cdf(7, 32, upper(7, 32, tail)) == pytest.approx(tail)
    with pytest.raises(ValueError):
        upper(0, 0, tail)


def test_no_dyad_straddles_the_split():
    rows = load(TRIAL / "reports-gold.json")
    a, b = split(rows)
    assert len(a) == len(b) == 32
    assert set(a).isdisjoint(b)
    rows[80:160] = [{**r, "block": 1} for r in rows[:80]]
    with pytest.raises(ValueError, match="collision"):
        split(rows)


def test_a_repair_cannot_cancel_pair_harm_and_selection_can_fail():
    old = np.ones(5120, bool)
    old[0] = False
    new = ~old
    changes = np.ones_like(old)
    blocks = np.arange(32)
    counts = measure(old, new, changes, blocks)
    assert counts["harmed_dyads"] == 32
    assert counts["repairs"] == 1
    _, chosen = screen(old, new, np.tile([0.0, 1.0, 0.0], (5120, 1)), blocks)
    assert chosen is None


def test_replay_and_reconcile_frozen_returns():
    result = evaluate()
    assert result == load(RESULT)
    row = next(r for r in result["calibration"] if r["cost"] == 2)
    stress = result["stress"]["q66c"]
    scores = load(TRIAL / "scores.json")
    assert (
        row["returns"] + stress["returns"]
        == scores["totals"]["all"]["event"]["returned"]
    )
    for key, groups in result["support"].items():
        for group, values in groups.items():
            for metric, count in values.items():
                assert scores["coverage"][key][group][metric] == count
