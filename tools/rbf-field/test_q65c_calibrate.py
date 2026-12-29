"""Public ridge normal equations, provenance and archive integrity controls."""

import numpy as np
import pytest
import q65c_calibrate as q


def test_unpenalized_intercept_and_residual_gradient():
    rng = np.random.default_rng(503)
    z = rng.normal(size=(25, 9)) + 4
    target = np.eye(6)[rng.integers(6, size=25)]
    specialist = rng.normal(size=(9, 6))
    axes, intercept = q.residual(z, target, specialist)
    error = z @ specialist + z @ axes + intercept - target
    np.testing.assert_allclose(error.mean(0), 0, atol=1e-12)
    np.testing.assert_allclose(z.T @ error, -0.1 * axes, atol=1e-10)


def test_constant_residual():
    z = np.eye(6)
    axes, intercept = q.residual(z, z + 2, np.eye(6))
    np.testing.assert_array_equal(axes, 0)
    np.testing.assert_array_equal(intercept, 2)


def test_refuses_mismatched_input_before_fitting(tmp_path):
    (tmp_path / "panel.json").write_text("[]")
    with pytest.raises(ValueError, match="archive"):
        q.train(tmp_path, tmp_path, tmp_path)
    assert not (tmp_path / "verbs.npz").exists()


def test_checkpoint_and_receipts():
    root = q.PUBLIC / "final"
    info = q.load(root / "calibration.json")
    assert info["trainer"] == q.sha(q.__file__)
    assert info["model"] == q.sha(root / "verbs.npz")
    assert info["rows"] == 1024 and info["penalty"] == 0.1
    assert info["verbs"] == list(q.VERBS)
    with np.load(root / "verbs.npz", allow_pickle=False) as data:
        assert data.files == ["axes", "intercept"]
        for name, shape in (("axes", (1024, 6)), ("intercept", (6,))):
            assert data[name].shape == shape and data[name].dtype == np.float64
            assert np.isfinite(data[name]).all()
    for archive, row in zip(
        (q.PUBLIC, q.PUBLIC / "confirmation"), info["training"], strict=True
    ):
        lock = q.load(archive / "fingerprints.json")
        assert row["panel"] == lock["inputs"]["panel.json"]
        assert row["lists"] == lock["inputs"]["lists.json"]
        assert row["batches"] == lock["source_batches"]
        assert row["rows"] == 512
