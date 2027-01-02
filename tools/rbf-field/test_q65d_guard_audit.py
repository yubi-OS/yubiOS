"""Independent checks of Q65d guard interventions and aggregate accounting."""

import shutil

import numpy as np
import pytest
import q65d_reader
from q53_data import load
from q56_select import Selector
from q60_acquire import swap
from q65d_guard_audit import ROOT, WIDTHS, checked, summarize, variants
from test_q65_reader import F, menu


@pytest.mark.parametrize("mode", ["low", "competition", "anchor"])
def test_score_reconstruction(tmp_path, monkeypatch, mode):
    shutil.copy(ROOT.parent / "weights/direction.npz", tmp_path)
    shutil.copy(ROOT.parent / "q64b/q64b-sign.json", tmp_path)
    reader = q65d_reader.Reader(tmp_path)
    rng = np.random.default_rng(65094)
    options = menu(29)["options"]
    frames = [o["frame"] for o in options]
    keys = rng.normal(size=(29, 1024))
    row = keys[3] if mode == "anchor" else rng.normal(size=1024)
    reader.fields[:, 40:] = 0
    reader.intercept[40:] = [0.49 if mode == "low" else 0.5, 0, 0, 0, 0, 0]
    for n, idx, lock in variants(reader, row, frames, keys):
        proposal = {"route": "event", "options": options[:n]}
        stock = Selector.select(reader, row, proposal, keys[:n])
        full = reader.select(row, proposal, keys[:n])
        assert idx["q56"] == stock["index"]
        assert idx["q65d"] == full["index"]
        assert lock == full.get("sender_locked", False)
        with monkeypatch.context() as patch:
            patch.setattr(
                q65d_reader,
                "constrained",
                lambda scores, *_: (int(scores.argmax()), False),
            )
            assert idx["unlocked"] == reader.select(row, proposal, keys[:n])["index"]
        if mode == "anchor":
            assert set(idx.values()) == {3} and not lock
        if not lock:
            assert idx["unlocked"] == idx["q65d"]
        else:
            assert frames[idx["old_verbs"]]["actor"] == stock["frame"]["actor"]


@pytest.mark.parametrize("width", [9, 29])
def test_seal_per_arm(width):
    sealed = {"stock": 5, "nine": 4, "q56": 19, "q65d": 18}
    stock, full = WIDTHS[width]
    picks = {"q56": sealed[stock], "q65d": sealed[full]}
    checked(width, picks, sealed)
    for name in (stock, full):
        with pytest.raises(ValueError, match="index drift"):
            checked(width, picks, {**sealed, name: 0})


def test_inert_and_binding_locks():
    bad = swap(F)
    inert = {"q56": bad, "q65d": bad, "old_verbs": bad, "unlocked": bad}
    cost = {**inert, "unlocked": F}
    gain = {"q56": F, "q65d": F, "old_verbs": dict(F, verb="mail"), "unlocked": bad}
    result = summarize([(F, choices, True) for choices in (inert, cost, gain)])
    assert result["locked"] == 3 and result["binding"] == 2
    assert result["locked_wrong_direction"] == 2
    assert result["binding_wrong_direction"] == 1
    assert result["unlocked"]["exact"] == {
        "before": 1,
        "q65d": 1,
        "repairs": 1,
        "breaks": 1,
    }
    assert result["old_verbs"]["verb"]["repairs"] == 1
    with pytest.raises(ValueError, match="sender lock"):
        summarize([(F, {**cost, "q65d": F}, True)])
    with pytest.raises(ValueError, match="unconstrained"):
        summarize([(F, cost, False)])


def test_archived_transitions():
    published = load(ROOT / "mechanism.json")["whole"]
    audit = load(ROOT / "guard-audit.json")
    assert set(audit) == {"request", "agenda", "clean", "single"}
    for group, widths in audit.items():
        for n, (stock, full) in WIDTHS.items():
            row = widths[str(n)]
            assert row["n"] == published[group]["n"]
            assert (
                row["binding_wrong_direction"]
                <= row["locked_wrong_direction"]
                <= row["locked"]
            )
            assert row["binding"] <= row["locked"] <= row["n"]
            for key, score in row["q56"].items():
                ref = published[group][full][stock][key]
                assert score["repairs"] == ref["repairs"]
                assert score["breaks"] == ref["losses"]
                assert score["q65d"] == ref["same_correct"] + ref["repairs"]
                for mode in ("q56", "unlocked", "old_verbs"):
                    stats = row[mode][key]
                    assert stats["q65d"] == score["q65d"]
                    assert (
                        stats["before"] + stats["repairs"] - stats["breaks"]
                        == score["q65d"]
                    )
