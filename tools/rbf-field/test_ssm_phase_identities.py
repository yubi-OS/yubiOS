"""Structural checks separate from downstream semantic comparisons."""

import json
import math

import numpy as np
import pytest
import ssm_phase_identities as phase


def test_roots_and_quadratic():
    data = phase.run()
    json.dumps(data, allow_nan=False)
    sums = data["roots"]["reciprocal_sums_n2_to_32"]
    assert sums[:5] == pytest.approx([0, 1, math.sqrt(2), phase.PHI, math.sqrt(3)])
    assert np.all(np.diff(sums) > 0)
    assert sums[-1] < 2
    assert data["quadratic"]["integer_congruence_through"] == 64
    assert data["quadratic"]["angles"] == 360


def test_no_angle_from_balanced_three_way_evidence():
    evidence = phase._evidence()
    assert evidence["three_way_resultant"] < 1e-14
    assert evidence["q31_arc_crossing"] == pytest.approx(0.7526820994458695)
    assert max(evidence["errors"].values()) < 1e-14


def test_softmax_discards_offset_and_keeps_complex_derivative():
    x = np.array([[0.0, 0.0], [-1e4, 1e4]])
    expected = np.array([[0.5, 0.5], [0, 1]])
    assert np.array_equal(phase._softmax(x + 12345), expected)
    shifted = phase._softmax(x[0] + np.array([1j * 1e-20, 0]))
    assert shifted.imag / 1e-20 == pytest.approx([0.25, -0.25])


def test_grid_and_harmonics():
    discrete = phase._discrete()
    assert discrete["character_entries"] == 256**2
    assert discrete["four_symbol_grid"] == 4**3
    assert discrete["errors"]["walsh_square"] == 0
    assert phase._heat()["degree_three_eigenvalue"] == 12


def test_residual_gate_rejects_nonfinite(monkeypatch):
    monkeypatch.setattr(phase, "_roots", lambda: {"errors": {"example": math.nan}})
    with pytest.raises(ArithmeticError, match="roots"):
        phase.run()
