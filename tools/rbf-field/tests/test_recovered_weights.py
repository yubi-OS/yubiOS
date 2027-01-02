"""Fast offline checks. No raw input kits or fitting are required."""

import hashlib

import numpy as np
import pytest
import recovered_weights as audit


def test_complete_release():
    audit.check(audit.OUT)


def test_q53_original_six_archives(tmp_path):
    target = tmp_path / "controls"
    stats = audit.read(audit.OUT / "q53.npz")
    audit.restore53(stats, target)
    fits = audit.load(audit.D / "fit.json")["fits"]
    assert len(list(target.iterdir())) == len(fits) == 6
    for fold, ref in fits.items():
        assert audit.sha(target / f"model{fold}.npz") == ref["weights"]
    with pytest.raises(FileExistsError):
        audit.restore53(stats, target)


def test_q53_damaged_scaler_writes_nothing(tmp_path):
    stats = audit.read(audit.OUT / "q53.npz")
    stats["4/hybrid/zs"][0] += 1
    with pytest.raises(ValueError, match="Q53 restored"):
        audit.restore53(stats, tmp_path / "empty")
    assert not (tmp_path / "empty").exists()


def test_q66d_original_float64_digest():
    params = audit.read(audit.OUT / "controls.npz")
    beta = params["transfer/all"]
    metadata = audit.load(audit.DATA / "q66d/transfer-fit.json")
    assert hashlib.sha256(beta.astype("<f8").tobytes()).hexdigest() == metadata["beta"]
    beta[1, 1] += 1
    with pytest.raises(ValueError, match="Q66d transfer"):
        audit.check_arrays("controls", params)


def test_role_probe_excludes_nonfinite_coefficients():
    with pytest.raises(ValueError, match="invalid weight"):
        audit.check_arrays("q65d", {"bad": np.full(22, np.nan)})
    with pytest.raises(ValueError, match="invalid role probe"):
        audit.check_arrays("q65d", {"bad": np.ones(21)})


def test_reject_object_arrays(tmp_path):
    path = tmp_path / "bad.npz"
    np.savez(path, bad=np.array([None], dtype=object))
    with pytest.raises(ValueError, match="Object arrays"):
        audit.read(path)


def test_q60_saved_reacquisition_differences():
    repeated = audit.load(audit.OUT / "q60-resumed.json")
    for key, prefix, matches in (("primary", "", 1), ("replica", "replica/", 7)):
        before = audit.load(audit.DATA / "q60" / prefix / "refits.json")
        observed = repeated[key]
        assert len(observed["arms"]) == len(before["arms"]) == 8
        assert (
            sum(
                observed["choice_sha256"][arm] == before["choice_sha256"][arm]
                for arm in observed["arms"]
            )
            == matches
        )
        for arm, row in observed["arms"].items():
            change = np.subtract(row["hits"], before["arms"][arm]["hits"])
            assert np.max(np.abs(change)) <= 1


def test_q60_fold_receipts_are_typed_and_complete():
    records = audit.load(audit.OUT / "q60-folds.json")
    assert len(records) == 132
    assert all(r["shape"] and len(r["sha256"]) == 64 for r in records.values())
    with pytest.raises(ValueError, match="Q60 diagnostic folds"):
        audit.fold_inventory({})


def test_q66d_residual_normal_equations():
    models = audit.read(audit.OUT / "probes.npz")
    audit.verify_alignment(models)
    models["q66d/coef"][0, 0] += 0.01
    with pytest.raises(AssertionError):
        audit.verify_alignment(models)
