"""Offline checks for Q65c trial membership, provenance and decisions."""

from collections import defaultdict
from itertools import groupby
from pathlib import Path

import pytest
import q65_events
import q65_recount
import q65_run
import q65c_panel
import q65c_replay
import ssm
from q53_data import load, save
from q65c_reader import Reader

TRIAL = q65_run.Q65C


def test_protocol():
    q65c_replay.checkpoints()
    assert TRIAL.arms == q65_recount.C_ARMS
    assert set(TRIAL.narrow) == set(q65_recount.NARROW)
    assert set(TRIAL.returns) <= set(TRIAL.arms)
    assert set(TRIAL.narrow) < set(TRIAL.returns)
    assert load(TRIAL.root / "inventory.json")["counts"] == q65c_panel.SIZES
    assert q65_run.Q65B.arms[-1] == "q65b"
    assert q65_run.DEFAULT.arms[-1] == "q65"
    with pytest.raises(ValueError):
        q65_run.archive("panel.json", guarded=True, trial=TRIAL)


def test_balanced_oppositions_and_edits():
    seen = q65c_panel.history()[1]
    blocks = defaultdict(set)
    for r in q65c_panel.controlled():
        if "block" not in r:
            continue
        assert q65c_panel.signature(r["facts"][0]) not in seen
        blocks[r["type"], r["block"], r["form"]].add(
            (r["flip"], r["facts"][0]["negative"], r["view"], r["text"])
        )
    assert len(blocks) == 128
    for rows in blocks.values():
        assert len(rows) == 12
        for _, triple in groupby(sorted(rows), key=lambda x: x[:2]):
            clean, cue, neutral = [r[-1] for r in triple]
            assert clean in cue and clean in neutral
            assert (
                sum(a != b for a, b in zip(cue.split(), neutral.split(), strict=True))
                == 1
            )


def test_frozen_menus_immutable(tmp_path):
    (tmp_path / "frozen").mkdir()
    save(tmp_path / "lists.json", load(TRIAL.root / "lists.json"))
    save(tmp_path / "frozen/lists.json", load(TRIAL.root / "lists.json"))
    q65_run.frozen(tmp_path, "lists", trial=TRIAL)
    save(tmp_path / "lists.json", {})
    with pytest.raises(ValueError, match="private Q65c lists"):
        q65_run.frozen(tmp_path, "lists", trial=TRIAL)
    save(tmp_path / "panel.json", [])
    save(tmp_path / "inventory.json", load(TRIAL.root / "inventory.json"))
    with pytest.raises(ValueError, match="changed Q65c panel"):
        q65_run.frozen(tmp_path, "panel", trial=TRIAL)


def test_live_switches(tmp_path):
    import shutil

    data = TRIAL.root.parent
    for file in ("weights/direction.npz", "q64b/q64b-sign.json"):
        shutil.copyfile(data / file, tmp_path / Path(file).name)
    for mode in ("q65c", "q65c-nine"):
        assert isinstance(ssm._selector(mode, tmp_path), Reader)
    assert type(ssm._selector("auto", tmp_path)).__module__ == "q65e_reader"
    assert type(ssm._selector("q56", tmp_path)).__module__ == "q56_select"
    for other in ("q65b", "evidence", "qualified", "guarded"):
        with pytest.raises(ValueError, match="one Q65"):
            q65_events.decode("Example.", None, None, {}, q65c=True, **{other: True})
