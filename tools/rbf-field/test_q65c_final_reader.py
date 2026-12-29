"""Check the isolated verb update and the invariants of the final trial."""

import numpy as np
import pytest
import q65_run
import q65c_final_reader as updated
import q65c_replay
import ssm
from q53_data import load, sha
from test_q65_reader import menu


@pytest.mark.parametrize("width", [9, 29])
def test_zero_delta_and_competitive_branch(tmp_path, width):
    import shutil

    model_path = tmp_path
    for name in ("q65/q65.npz", "q64b/q64b-sign.json", "weights/direction.npz"):
        shutil.copy(updated.ROOT.parents[1] / name, tmp_path)

    rng = np.random.default_rng(224)
    mode = "q65c-calibrated-nine" if width == 9 else "q65c-calibrated"
    reader = ssm._selector(mode, model_path)
    assert isinstance(reader, updated.Reader)
    proposal = menu(width)
    keys = rng.normal(size=(width, 1024))
    for mass in [0.5, 0.9, 0.49]:
        reader.fields[:, 40:] = 0
        reader.intercept[40:] = mass, 0, 0, 0, 0, 0
        if mass < 0.5:
            reader.constant[:] = 0
            reader.delta[:] = 0
        for row in (keys[5], rng.normal(size=1024)):
            uncorrected = updated.Registered.select(reader, row, proposal, keys)
            result = reader.select(row, proposal, keys)
            assert result == dict(uncorrected, selector="q65c-calibrated")
            assert not result["verified"]


def test_invalid_correction(tmp_path):
    file = tmp_path / "weights.npz"
    np.savez(file, axes=np.zeros((1024, 6)), intercept=np.full(6, np.nan))
    with pytest.raises(ValueError, match="checksum"):
        updated.parameters(file, "bad")
    with pytest.raises(ValueError, match="invalid"):
        updated.parameters(file, sha(file))


def test_disjoint_panels_and_weights():
    root = q65_run.FINAL.root
    inv = load(root / "inventory.json")
    assert (
        inv["archive"]["joint.json"]
        == load(q65_run.CONFIRM.root / "inventory.json")["panel"]
    )
    assert not inv["repeated_reports"] and not any(inv["overlap"].values())
    receipts = load(root / "calibration.json")
    assert receipts["rows"] == 1024
    assert inv["panel"] not in [r["panel"] for r in receipts["training"]]
    assert (
        receipts["model"]
        == load(root / "fit.json")["correction"]
        == sha(root / "verbs.npz")
    )
    assert q65c_replay.fingerprints(root=root)["repository"] > 0
