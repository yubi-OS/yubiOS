"""Geometry and feedback checks without any private embeddings."""

import json

import numpy as np
import pytest
import ssm_pi_geometry as pi
from q53_data import load, save
from ssm_cross_panel import ROOT, panel, texts
from ssm_cross_route import SWAP, Y, unit
from ssm_information import covariance_log_density


def test_rank_and_contrast_are_different():
    x = np.random.default_rng(66).uniform(-1, 1, (512, 16))
    order, pooled, err = pi._class_scores(x)
    for rank in order.values():
        np.testing.assert_array_equal(rank[:, 0], order["cosine"][:, 0])
    for name in ("angular", "sigmoid", "gaussian_1", "gaussian_1024"):
        np.testing.assert_array_equal(order[name], order["cosine"])
    for name in ("gaussian_1", "gaussian_1024"):
        np.testing.assert_allclose(pooled[name], 1024 * pooled["cosine"])
    for name in ("angular", "sigmoid", "density_mixture", "gelu"):
        assert ((pooled[name] < 0) != (pooled["cosine"] < 0)).any()
    assert err.max() < 0.00048
    with pytest.raises(ValueError):
        pi._class_scores(x[:, :15])


def test_constant_cosine_is_tied():
    order, pooled, err = pi._class_scores(np.zeros((1, 16)))
    for rank in order.values():
        np.testing.assert_array_equal(rank[0], np.arange(16))
    for name, x in pooled.items():
        if name != "nearest":
            np.testing.assert_allclose(x, 0, atol=1e-12)
    assert err[0] == 0


def test_matched_gaussian_agrees_with_full_covariance():
    rng = np.random.default_rng(104)
    q = unit(rng.normal(size=(4, 9)))
    r = unit(rng.normal(size=(16, 9)))
    out = pi._matched(q, r)
    swap = pi._matched(q, r[SWAP])
    for key in out:
        np.testing.assert_allclose(out[key], -swap[key], atol=1e-13)
    for arm, mask in [("all", np.ones(16, bool)), ("passive", np.arange(16) % 4 >= 2)]:
        v = r[mask]
        y = Y[mask]
        a, b = v[y > 0].mean(0), v[y < 0].mean(0)
        err = v - np.where(y[:, None] > 0, a, b)
        cov = np.eye(9) / 9 + err.T @ err / len(v)
        ratio = [
            covariance_log_density(x - a, cov) - covariance_log_density(x - b, cov)
            for x in q
        ]
        np.testing.assert_allclose(out[arm + "_gaussian"], ratio, atol=1e-12)
        np.testing.assert_allclose(
            out[arm + "_centered"], out[arm + "_raw"] - (a + b) @ (a - b) / 2
        )
    np.testing.assert_allclose(out["all_raw"], q @ r.T @ Y / 8)


def test_separation_is_not_a_pair_decision():
    v = pi._paired(np.array([[1.0, -1.0], [2.0, 1.0], [-1.0, 1.0], [0.0, 1.0]]))
    assert v["positive_separation"] == 2
    assert v["bias_dominated"] == v["both_correct"] == v["tie_rows"] == 1
    assert v["both_reversed"] == 1
    assert v["same_sender"] == 2


def test_independent_vector_bank_and_no_sender_label_inputs():
    rows = [r for r in panel() if r["split"] == "prose"][:2]
    rng = np.random.default_rng(64)
    bank = {t: rng.normal(size=48) for t in texts(rows)}
    model = load(ROOT / "fit.json")
    out = pi._panel(rows, bank, model)
    json.dumps(out, allow_nan=False)
    n = out["mentions"]
    flipped = [dict(r, facts=[[1 - y, q, l] for y, q, l in r["facts"]]) for r in rows]
    other = pi._panel(flipped, bank, model)
    assert out["ranking"] == other["ranking"]
    for name, result in out["readers"].items():
        reverse = other["readers"][name]
        assert (
            result["both_correct"] + result["same_sender"] + result["both_reversed"]
            == n
        )
        assert result["unique"] == reverse["unique"]
        assert result["delivered"] == reverse["delivered"]
        assert result["correct"] + reverse["correct"] == n
        assert result["input_correct"] + reverse["input_correct"] == n


def test_bad_fit_and_capture_rejected(tmp_path, monkeypatch):
    save(tmp_path / "capture.json", load(ROOT / "capture.json"))
    save(tmp_path / "fit.json", {})
    monkeypatch.setattr(pi, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="changed fit"):
        pi.run(tmp_path)
    (tmp_path / "fit.json").write_bytes((ROOT / "fit.json").read_bytes())
    monkeypatch.setattr(pi, "load_bank", lambda _: ([], ({}, {})))
    with pytest.raises(ValueError, match="changed capture"):
        pi.run(tmp_path)
