"""Independent vector-space checks for the G1–4 geometry diagnostic."""

import json
from itertools import pairwise

import numpy as np
import pytest
import ssm_phase_geometry as g


def panel():
    r = np.random.default_rng(2).normal(size=(2, 3, 20, 30))
    r /= np.linalg.norm(r, axis=-1, keepdims=True)
    q = r[:, :, 4:12].reshape(2, 3, 2, 4, -1).copy()
    return r, q


def test_lens():
    p = np.array([1.0, 0, 0])
    x = np.array([p, -p, [0, 1.0, 0]])
    z = g.lens(x, p, 2.0)
    np.testing.assert_allclose(z, [p, -p, [-0.6, 0.8, 0]])
    np.testing.assert_allclose(g.lens(z, p, 0.5), x, atol=1e-15)


def test_margin_control():
    rng = np.random.default_rng(9)
    b = rng.random((60, 6)) > 0.5
    c = g.margins(b, rng)
    assert np.any(c != b)
    for axis in (0, 1):
        np.testing.assert_array_equal(c.sum(axis), b.sum(axis))


def test_walsh_reversal_and_energy():
    x = np.random.default_rng(7).normal(size=(3, 24, 60))
    arms, stats = g.walsh(x)
    assert stats["signed_max_error"] < 1e-14
    assert stats["euler_max_error"] < 1e-14
    assert stats["parseval_max_error"] < 1e-14
    np.testing.assert_allclose(arms["signed"], x, atol=1e-14)
    rev = x.reshape(-1, 20).copy()
    # A Y half-turn swaps groups of four within each bank, preserving neutral keys.
    rev[:, 4:] = rev[:, 4:].reshape(-1, 2, 2, 4)[:, :, ::-1, :].reshape(-1, 16)
    np.testing.assert_allclose(arms["role_halfturn"], rev.reshape(x.shape), atol=1e-14)
    np.testing.assert_allclose((arms["amplitude"] ** 2).sum(-1), (x**2).sum(-1))
    np.testing.assert_allclose(
        g.walsh(rev.reshape(x.shape))[0]["amplitude"], arms["amplitude"], atol=1e-14
    )


@pytest.mark.parametrize("fixed", [True, False])
def test_gram_vs_explicit_feedback(fixed):
    r, q = panel()
    r = r.reshape(2, 60, -1)
    q = q.reshape(2, 24, -1)
    rt = r.swapaxes(-1, -2)
    grid = g.steps(g.PHI)
    assert len(grid) == 7 and grid[0] == 4 and grid[-1] == 64
    np.testing.assert_allclose(np.diff(grid)[1:-1], grid[:-3])
    k, theta, _ = g.feedback(grid, q @ rt, r @ rt, fixed)
    y = q.copy()
    for s, t in pairwise(grid):
        weights = np.exp((64 if fixed else s) * (y @ rt))
        y = y * (s / t) + (1 - s / t) * (weights / weights.sum(-1, keepdims=True) @ r)
    np.testing.assert_allclose(k, y @ rt, atol=2e-14)
    cos = (y * q).sum(-1) / np.linalg.norm(y, axis=-1)
    np.testing.assert_allclose(np.cos(theta), cos, atol=2e-14)


def test_max_event_then_mass_and_ties():
    s = np.zeros((1, 2, 60))
    s[0, 0, 20] = 1
    s[0, 0, 20:40][g.KEY == 1] = 0.99
    s[0, 0, 40:] = 0.999
    e, p, info = g.recognize(s)
    assert e.tolist() == [[1, 0]]
    assert p[0, 0] > 0.8 and np.isclose(p[0, 1], 0.5)
    assert info["event_ties"] == info["direction_ties"] == 1


def test_run_and_chart_independence():
    r, q = panel()
    a = g.run(r, q)
    json.dumps(a, allow_nan=False)
    assert a["n"] == 48
    assert a["arms"]["native"]["joint"] == 48
    assert a["arms"]["signed"]["joint"] == 48
    assert a["arms"]["role_halfturn"]["joint"] == 0
    assert a["arms"]["log256_vary"]["changed_vs_log256"] == 0
    for arm in a["arms"].values():
        assert arm["mass_error"] < 1e-14
        assert (
            arm["event_changed"] + arm["same_event_flipped"] + arm["agreed_both"] == 48
        )
        assert arm["joint"] == 48 + arm["gained"] - arm["lost"]
    for name, control in (("two", "log4"), ("sqrt2", "log8")):
        np.testing.assert_allclose(
            a["schedules"][name]["grid"], a["schedules"][control]["grid"]
        )
    other = g.run(r, -q)["charts"]
    for x, y in zip(a["charts"], other, strict=True):
        assert all(
            y[k] == v
            for k, v in x.items()
            if k not in ("pole_edits", "mean_chord_gain")
        )
    assert a["lenses"]["rms"]["inverse_error"] < 1e-13


def test_invalid_panel():
    r, q = panel()
    with pytest.raises(ValueError, match="aligned unit"):
        g.run(r, 2 * q)


def test_edit_includes_identity_and_single_toggle():
    b = np.array([[0, 0], [1, 1], [0, 1]], dtype=bool)
    after, gain = g.edit(b, np.zeros(2), np.ones(2), np.eye(2))
    assert gain[0] == 0 and np.all(gain[1:] > 0)
    assert np.array_equal((after != b).sum(1), [0, 1, 1])


def test_fourier_fit_and_null():
    x = np.linspace(-1, 1, 50)
    y = np.column_stack((x, np.sin(np.pi * (x + 1) / 2)))
    assert np.max(abs(g.fourier(y, y) - y)) < 0.01
    null = g.entropy_null(np.eye(8, dtype=bool), 1)
    assert null["draws"] == 128
    assert null["z"] is None
    assert null["lower_tail"] == 1
    assert null["observed_bits"] == 3


def test_covariance_in_ambient_coordinates():
    ref, q = panel()
    r = ref[0].reshape(60, -1)
    scores = q[0].reshape(24, -1) @ r.T
    result = g.local_growth(scores[None], (r @ r.T)[None], 4)
    rates = []
    for w in g.soft(4 * scores):
        x = r - w @ r
        rates.append(4 * np.linalg.eigvalsh((x.T * w) @ x)[-1] - 1)
    assert abs(np.mean(rates) - result["mean_rate"]) < 1e-14
    assert result["positive"] == sum(v > 0 for v in rates)
    assert result["total_mass_error"] < 1e-12
