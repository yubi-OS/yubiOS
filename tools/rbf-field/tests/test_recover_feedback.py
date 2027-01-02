"""Offline checks for the historical scalar recovery."""

import numpy as np
import pytest
import recover_feedback as feedback


def test_offline_recount():
    assert feedback.audit(feedback.ROOT) == {
        "panels": 50,
        "rows": 38570,
        "positions": 612797,
        "missing": 0,
        "archived": 45078,
        "recomputed": 567719,
        "scored": 344945,
        "direction_gaps": 4557,
    }


def test_offsets_and_sign_with_absent_menu(tmp_path):
    rec = feedback.Record(tmp_path)
    rec.put("sample", [[], [0.75, 0.25], [], [0.25, 0.75], []], "recomputed", "test")
    data = rec.data
    np.testing.assert_array_equal(data["sample_offsets"], [0, 0, 2, 2, 4, 4])
    np.testing.assert_array_equal(data["sample_cos_delta"], [0, -0.5, 0, 0.5])
    feedback.validate_panel(data, "sample", rec.index["sample"])
    data["sample_cos_delta"] *= -1
    with pytest.raises(ValueError, match="sample_cos_delta"):
        feedback.validate_panel(data, "sample", rec.index["sample"])


def test_altered_reverse_gap(tmp_path):
    table = feedback.load(feedback.ROOT / "archived-gaps.json")
    table["q57"][0][2] += 0.1
    feedback.save(tmp_path / "archived-gaps.json", table)
    (tmp_path / "middle.npz").symlink_to(feedback.ROOT / "middle.npz")
    with pytest.raises(ValueError, match="score gap"):
        feedback.verify_gaps(tmp_path)


def test_archive_preflight_before_replay(tmp_path):
    (tmp_path / "ssm-q53-replay.zip").write_bytes(b"test")
    with pytest.raises(ValueError, match="ZIP drift"):
        feedback.replay(tmp_path, tmp_path)
