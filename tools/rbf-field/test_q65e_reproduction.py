"""Reproduction boundaries for the primary and matched date intervention."""

import pytest
import q65c_replay
import q65e_undated as undated
from q53_data import load, save
from q65_run import Q65E, frozen


def test_public_lock_is_code_and_model_only():
    manifest = load(Q65E.root / "fingerprints.json")
    assert set(manifest) == {"repository", "algorithm"}
    assert all(
        p.startswith(("tools/rbf-field/", "papers/data/rbf-field/"))
        for p in manifest["repository"]
    )
    assert q65c_replay.fingerprints(root=Q65E.root) == {
        "repository": len(manifest["repository"])
    }


def test_incomplete_kit_cannot_verify(tmp_path):
    save(tmp_path / "private-receipts.json", {"inputs": {}})
    with pytest.raises(ValueError, match="incomplete private"):
        q65c_replay.fingerprints(tmp_path, root=Q65E.root)


def test_changed_offsets_fail_before_scoring(tmp_path):
    save(tmp_path / "private-receipts.json", {"inputs": {"design.json": "invalid"}})
    save(tmp_path / "design.json", load(Q65E.root / "design.json"))
    with pytest.raises(ValueError, match="source design"):
        frozen(tmp_path, "design", trial=Q65E)


def test_dated_intervention_targets_both_signs(monkeypatch):
    def rows(_):
        return [
            {
                "type": "request",
                "facts": [{"negative": bool(i % 2)}],
                "text": "Event on Saturday.",
            }
            for i in range(384)
        ] + [{"type": "single", "text": "Other on Saturday."}]

    monkeypatch.setattr(undated.q65e_panel, "rows", rows)
    out = undated.undated(None)
    assert {row["text"] for row in out[:-1]} == {"Event."}
    assert out[-1]["text"] == "Other on Saturday."
    monkeypatch.setattr(undated.q65e_panel, "rows", lambda _: rows(None)[1:])
    with pytest.raises(ValueError, match="wrong number"):
        undated.undated(None)


def test_supplement_never_writes_to_registered_study(tmp_path):
    with pytest.raises(RuntimeError, match="registered trial"):
        undated._rebuild(tmp_path, tmp_path, tmp_path)
