"""Analytical controls and degenerate cases for the Archimedes replay."""

import json
from math import pi, sqrt

import numpy as np
import pytest
import ssm_arch_geometry as arch


def test_perpendicular_construction_includes_major_arcs():
    data = arch.broken_chords()
    assert data["triples"] == 961
    assert data["major_BC_arcs"] == 465
    assert max(data["errors"].values()) < 1e-13


def test_swap_is_reflection_not_an_extra_label():
    for a, b in [(0, -2), (-4, 0), (3, 3), (2, -2), (2, -1)]:
        z = arch._circle(a, b)
        assert arch._circle((a + b) / 2, (a - b) / 2) == pytest.approx(
            z.imag + 1j * z.real
        )
        assert z == arch._circle(-a, -b)
    with pytest.raises(ValueError, match="undefined"):
        arch._circle(0, 0)
    data = arch.signed_pairs()
    assert data["signed_pairs"] == 1088
    q = data["fibonacci_normalized_abs_quadratic"]
    assert q["8"] == pytest.approx(1 / (34**2 + 21**2))
    assert 0 < q["64"] < 1e-26


def test_cross_ratio_survives_changed_chords():
    study = arch.pentagon()
    ratios = study["diagonal_to_side_range"]
    assert ratios["1"] == pytest.approx([(1 + sqrt(5)) / 2] * 2)
    assert ratios["4"][0] < 1 < ratios["4"][1]
    assert max(study["errors"].values()) < 1e-13


def test_spiral_family_and_rbf_split():
    study = arch.spirals()
    assert study["pairs"] == 771 * 770 // 2
    assert study["end_radii"] == pytest.approx([9, (47 + 21 * sqrt(5)) / 2, 256])
    assert max(study["errors"].values()) < 1e-12


def test_both_hemispheres_and_rounded_pole():
    radius = np.array([0, 1e-9, 0.5, 1.0, 3, 1e9])
    x = arch._lift(radius, 0.35)
    np.testing.assert_allclose(arch.recover_radius(x), radius, rtol=1e-14)
    assert np.isnan(arch.recover_radius([0, 0, -1]))
    for invalid in [[1, 2], [np.inf, 0, 0], [0, 0, np.nan]]:
        with pytest.raises(ValueError):
            arch.recover_radius(invalid)


def test_storage_precision_and_direction_loss():
    data = arch.storage()
    assert data["direct_quotient_float64_first_pole_exponent"] == 27
    for dtype, pole, lost in (
        ("float16", 7, 5),
        ("float32", 13, 0),
        ("float64", 28, 0),
    ):
        f = data["stored"][dtype]
        assert f["height"]["first_missing_power_of_two"] == pole
        assert f["all"]["missing"] == lost
        assert f["all"]["worst_finite_relative_error"] < 1e-3


def test_golden_is_the_unique_positive_fixed_point_in_grid():
    study = arch.reversal()
    ratios = np.array(study["ratios"])
    threshold = study["critical_opposing_to_current"]
    assert np.flatnonzero(np.isclose(ratios, threshold)).tolist() == [2]
    assert threshold[-1] == pytest.approx(0.5)
    assert max(study["errors"].values()) < 1e-13


def test_finite_heat_and_variance_require_their_own_weights():
    result = arch.basel()
    assert 1 / 257 < result["tail"] < 1 / 256
    assert result["truncated_saw_mean_square"] < 1 / 3
    assert np.all(np.diff(result["rod_energy"]) < 0)
    assert result["rod_energy"][0] < 8 / 3
    assert result["independent_variance"] < pi**2 / 6 < result["correlated_variance"]
    assert max(result["errors"].values()) < 1e-12


def test_floor_certificates_and_json_replay():
    data = arch.run()
    assert json.loads(json.dumps(data, allow_nan=False)) == data
    basel = data["digits"]["basel"]
    power = data["digits"]["pi_power"]
    assert len(basel) == len(power) == 216
    assert basel.startswith("16449340668482264364") and basel.endswith("489036082327")
    assert power.startswith("579488403236") and power.endswith(
        "005797128087786583818699240"
    )


def test_nonfinite_control_blocks_replay(monkeypatch):
    monkeypatch.setattr(arch, "spirals", lambda: {"errors": {"nan": float("nan")}})
    with pytest.raises(ArithmeticError, match="spirals"):
        arch.run()
