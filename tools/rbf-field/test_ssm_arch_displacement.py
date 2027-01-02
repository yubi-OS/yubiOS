"""Independent controls on matched sender fields and displacement metrics."""

import json

import numpy as np
import pytest
import ssm_arch_displacement as d
from ssm_cross_route import Y


def _sample():
    rng = np.random.default_rng(51042)
    ref = rng.normal(size=(2, 16, 32))
    queries = rng.normal(size=(2, 12, 32))
    truth = rng.integers(2, size=(2, 12))
    return ref, queries, truth


def test_matched_field_and_walsh():
    ref, q, labels = _sample()
    out = d.run(d._unit(ref), d._unit(q), labels)
    json.dumps(out, allow_nan=False)
    p = out["probability"]
    for k in ("walsh", "raw", "weighted_angular_only"):
        assert p[k]["tv"] < 1e-12
        assert p[k]["correct"] == p["unit_correct"]
    assert p["role_half_turn"]["correct"] == q.shape[0] * q.shape[1] - p["unit_correct"]
    assert p["role_half_turn"]["rescued"] + p["role_half_turn"]["lost"] == 24
    for k in ("contract", "expand"):
        assert p[k]["tv"] > 0
        assert p[k]["reference_motion"] > 0
        assert p[k]["mass_error"] < 1e-12


def test_raw_uses_distinct_radii():
    ref, q, labels = _sample()
    out = d.run(ref, q, labels)["probability"]
    raw = ((q[:, :, None, :] - ref[:, None, :, :]) ** 2).sum(-1)
    mass = d.soft(-32 * raw)
    unit = d.soft(64 * d._keys(d._unit(q), d._unit(ref)))
    assert out["raw"]["correct"] == ((mass @ Y < 0) == labels).sum()
    assert out["raw"]["tv"] == pytest.approx(abs(unit - mass).sum(-1).mean() / 2)
    assert out["mean_radial_squared"] + out["mean_angular_squared"] == pytest.approx(
        raw.mean()
    )


def test_probability_motion_budget():
    ref = np.zeros((1, 16, 2))
    ref[0, :, 0] = Y
    p = np.zeros((1, 1, 16))
    p[0, 0, [0, 4]] = [0.4, 0.6]
    q = p.copy()
    q[0, 0, [0, 4]] = [0.65, 0.35]
    a = d._transfer(p, q, ref, -ref, np.array([[0]]))
    assert a["tv"] == pytest.approx(0.25)
    assert a["efficiency"] == pytest.approx(1.0)
    assert a["gained_on_true_keys"] == pytest.approx(0.25)
    assert a["reference_motion"] == pytest.approx(0.6)
    assert a["mean_shift"] == pytest.approx(0.1)
    assert a["reweight"] == pytest.approx(0.5)


@pytest.mark.parametrize("ratio", [d.PHI, 64 / (4 * d.PHI**5), 2, 1.25])
def test_crossing_threshold_and_ties(ratio):
    start = np.array([1.0, -1.0, 1.0, -1.0, 1.0])
    mean = -start * np.array([1.1, 1.1, 0.9, 0.9, 1]) / (ratio - 1)
    end = (start + (ratio - 1) * mean) / ratio
    assert d._flip_test(start, mean, end, ratio) == (2, 4)
    with pytest.raises(ArithmeticError):
        d._flip_test(start, mean, -end, ratio)


def test_affine_tie_and_priority():
    x = np.array([[[1.0, 0], [0.0, 1], [-1.0, 0], [0.0, -1]]])
    axis = np.array([[[2.0, 0]]])
    end = -x
    truth = np.array([[0, 1, 1, 0]])
    a = d._margin_summary(x, end, axis, truth, 1.0)
    # Plane x_1=1/2. Distances in angle pi/3, pi/6, 2pi/3, pi/6.
    assert a["mean_tie_radians"] == pytest.approx(np.pi / 3)
    assert a["mean_tie_distance"] == pytest.approx(0.75)
    assert a["mean_parallel_abs"] == pytest.approx(1)
    assert a["mean_perpendicular"] == pytest.approx(1)
    assert a["checks"] == 1
    assert a["expected_errors_reached"] == pytest.approx(1 / 3)
    assert a["random_expected"] == pytest.approx(0.25)
    assert a["lost"] == 2


def test_no_fold_leakage_or_double_counting():
    ref, q, truth = _sample()
    anchors = ref[:, [0, 4], :]
    out = d.run(ref, q, truth, q.copy(), anchors)
    other = d.run(ref, q, 1 - truth, q.copy(), anchors)
    assert out["return"]["mean_unit_distance"] == 0
    assert out["return"]["identity_error"] < 1e-13
    assert out["return"]["auc_switch"] is None
    assert out["via_nearest"]["mean_length"] > 0
    for name in ("correct", "wrong"):
        stats = out["via_nearest"][name]
        assert stats["preserved"] == stats["n"]
    for key, p in out["schedules"].items():
        assert p["gram_error"] < 1e-12
        assert p["mean_path"] >= p["mean_net"] - 1e-14
        assert p["mean_fisher_retracing"] >= 0
        opposite = other["schedules"][key]
        assert p["step_rescues"] == opposite["step_losses"]
        assert p["strict_flips"] == opposite["strict_flips"]
        assert p["mean_path"] == opposite["mean_path"]
    assert out["schedules"]["golden"]["full_phi_checks"] == 24 * 5
    assert out["schedules"]["golden"]["threshold_checks"] == 24 * 6


def test_reference_permutation_and_registered_projection():
    ref, q, truth = _sample()
    ret = np.roll(q, 1, axis=1)
    anchors = ref[:, [0, 4], :]
    out = d.run(ref, q, truth, ret, anchors)
    perm = d.run(ref, q, truth, ret, anchors[:, ::-1, :])
    for case in ("return", "golden_tie"):
        assert out[case]["correct"] + perm[case]["correct"] == 24
        assert out[case]["projection_error"] < 1e-12
        assert out[case]["mean_tie_distance"] == perm[case]["mean_tie_distance"]
    assert out["offset_return"] == perm["offset_return"]
    raw = (ret - q) ** 2
    r = out["return"]
    assert r["mean_raw_radial_squared"] + r[
        "mean_raw_angular_squared"
    ] == pytest.approx(raw.sum(-1).mean())


def test_bad_input():
    ref, q, truth = _sample()
    for args in [
        (ref[:, :15], q, truth),
        (ref, q, truth + 2),
        (ref, q * 0, truth),
        (ref, q, truth, q[:, :2]),
        (ref, q, truth, q, ref[:, [0, 0]]),
    ]:
        with pytest.raises(ValueError):
            d.run(*args)
