"""The matched Q56 study must use the same two event alternatives throughout."""

import json

import numpy as np
import pytest
import ssm_arch_q56 as q
from q53_data import HERE, load
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE, challenge
from q55b_generate import parse
from q55b_reference import training
from q56_reference import references
from q56_select import Selector


def test_q56_fresh_compositions():
    strings = q.texts()
    assert len(strings) == len(set(strings)) == 288
    assert not set(strings).intersection(training())
    assert not set(strings).intersection(references())
    old = challenge()
    for name in ("q55_phrases", "q55b_blind", "q56_blind", "q56v_blind"):
        old.extend(load(HERE / f"{name}.json"))
    old_pairs = {(frozenset([r["actor"], r["recipient"]]), r["verb"]) for r in old}
    assert all((frozenset([a, b]), v) not in old_pairs for a, b, v, _, _ in q.CASES)
    assert not set(strings).intersection(r["text"] for r in old)
    assert len({frozenset([a, b]) for a, b, *_ in q.CASES}) == 16
    assert {v for _, _, v, _, _ in q.CASES} == set(PAST)
    assert {n for _, _, _, n, _ in q.CASES} == set(NUMBERS)
    assert {i for *_, i in q.CASES} == set(ITEMS)


def test_same_options_and_only_names_swapped():
    for prop, pairs in q.trials():
        assert prop["route"] == "event"
        f, g = prop["options"]
        assert parse(f["text"]) == f["frame"]
        assert parse(g["text"]) == g["frame"]
        a, b = f["frame"]["actor"], f["frame"]["recipient"]
        assert g["frame"] == dict(f["frame"], actor=b, recipient=a)
        assert f["frame"]["negative"] is False
        for k, (x, y) in enumerate(pairs):
            assert x.replace(a, "#").replace(b, a).replace("#", b) == y
            assert (x.index(a) < x.index(b)) == (k % 2 == 0)
            assert (" by " in x) == (k % 4 >= 2)


def test_q56_synthetic(tmp_path, monkeypatch):
    # Use the real selector with a synthetic zero-role checkpoint. Opposing
    # unit directions ensure a correct choice by cosine for every query.
    np.savez(
        tmp_path / "direction.npz",
        people=PEOPLE,
        mean=np.zeros(1024),
        voice=np.zeros(1024),
        offset=0.0,
        axes=np.zeros((2, 1024, 16)),
    )
    bank = {}
    vectors = np.eye(2, 1024)
    for prop, pairs in q.trials():
        for k, option in enumerate(prop["options"]):
            bank[option["text"]] = vectors[k]
        for x, y in pairs:
            bank[x], bank[y] = vectors
    with pytest.raises(ValueError, match="checkpoint"):
        q.run(bank, tmp_path)
    monkeypatch.setattr(q, "DIRECTION", q.sha(tmp_path / "direction.npz"))
    result = q.run(bank, tmp_path)
    json.dumps(result, allow_nan=False)
    assert result["overall"]["q56"] == result["overall"]["chord"]
    assert result["overall"]["near_matches"] == 256
    assert result["overall"]["q56"]["both_correct"] == 128
    assert all(cell["q56"]["both_correct"] == 32 for cell in result["grammar"].values())
    for _, pairs in q.trials():
        for x, y in pairs:
            bank[x], bank[y] = (
                0.9 * vectors[1] + 0.1 * vectors[0],
                0.9 * vectors[0] + 0.1 * vectors[1],
            )
    rev = q._compare(bank, Selector(tmp_path))["overall"]
    assert rev["near_matches"] == 0 and rev["chord"]["both_reversed"] == 128


def test_metrics_cover_all_and_tie_counts():
    pair_stats = q._summarize(
        [[(0, 0, 0), (1, 0, 0)], [(0, 0, 1), (0, 1, 0)], [(1, 0, 0), (0, 1, 0)]]
    )
    assert pair_stats["q56"] == {
        "pairs": 3,
        "both_correct": 1,
        "both_reversed": 1,
        "same_sender": 1,
        "individual_correct": 3,
    }
    assert pair_stats["chord_gained"] == 2 and pair_stats["chord_lost"] == 1
