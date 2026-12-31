"""Checks that do not require any private observation or network access."""

from collections import Counter

import numpy as np
import pytest
from q53_data import load, sha
from q55b_generate import parse
from q66c_event import Event, comparison, predict, regression
from q66c_inventory import recount
from q66c_measure import ballot, counterfactuals, paired
from q66c_scenarios import TRIAL, train
from q66c_trial import decode, source
from ssm_weights import parts


def test_collection():
    ids = set()
    pairs = set()
    for label, n in [("learn", 3584), ("reports", 5120), ("open", 160)]:
        texts = load(TRIAL / (label + ".json"))
        rows = load(TRIAL / (label + "-gold.json"))
        assert len(rows) == len(set(texts)) == len(texts) == n
        assert not ids.intersection(texts)
        ids.update(texts)
        if label == "open":
            assert Counter(r["kind"] for r in rows) == dict.fromkeys(
                ["known", "names", "one", "verbs", "both"], 32
            )
            assert len({r["action"] for r in rows if r["kind"] == "verbs"}) == 32
            continue
        current = {
            tuple(sorted((r["fact"]["actor"], r["fact"]["recipient"]))) for r in rows
        }
        assert not current.intersection(pairs)
        assert len(current) == (56 if label == "learn" else 64)
        pairs.update(current)
    old = train()
    assert [r.pop("text") for r in old] == load(TRIAL / "learn.json")
    assert old == load(TRIAL / "learn-gold.json")


def test_number_edits():
    rows = load(TRIAL / "reports-gold.json")
    totals = counterfactuals(rows, [r["fact"]["count"] for r in rows])["all"]
    assert totals["quartets"] == totals["both_edits_correct"] == 512
    assert totals["count_both_correct"] == totals["nuisance_both_correct"] == 1024
    fooled = counterfactuals(rows, [r["other"] for r in rows])["all"]
    assert fooled["count_changes"] == fooled["nuisance_unchanged"] == 0


def test_centering_and_comparison():
    x = np.arange(40, dtype=float).reshape(8, 5)
    y = np.eye(8)
    # The real encoder has a fixed 1024-dimensional input.
    x = np.pad(x, ((0, 0), (0, 1019)))
    assert np.allclose(predict(x, regression(x, y)).mean(0), y.mean(0))
    a = np.eye(10)[[1, 2]]
    b = np.column_stack([a[::-1], a])
    left, right, z = comparison(a, b)
    assert left.tolist() == [1, 2] and right.tolist() == [2, 1]
    assert np.array_equal(z[:, [4, 9, 14]], np.array([[-1, 1, -1]] * 2))


def test_local_reader(tmp_path):
    for file in ("event.npz", "roles.npz"):
        (tmp_path / file).write_bytes(parts(file)[0].read_bytes())
    gen = Event(tmp_path)
    v = gen.base.router["weights"][:, 0].astype("<f4")
    path = tmp_path / "query.f32"
    v.tofile(path)
    out = decode(path, tmp_path)
    assert out["verified"] is False and out["qualified_day_supported"] is False
    assert len(out["options"]) == 29 and out["selected"] is None
    assert {parse(o["text"])["count"] for o in out["options"]} == {gen.read(v)}
    with pytest.raises(ValueError, match="one observation"):
        gen.read(np.stack((v, v)))
    ctrl = decode(path, tmp_path, inventory=True)
    assert bool(ctrl["options"]) == bool(ctrl["support"]["passes"]["inventory"][0])
    assert gen.meta["parameters"] == sha(TRIAL / "event.npz")


def test_source_return():
    out = source("Otis gave 2 cards and 7 stamps to Joy and Neil, respectively.")
    assert [f["recipient"] for f in out["readback"]] == ["Joy", "Neil"]
    assert not out["verified"]


def test_inventory():
    records = load(TRIAL / "support.json")
    out = recount(records)
    assert len(out["inventory"]) == 5280
    assert all(x <= y for x, y in zip(out["inventory"], out["no_filter"], strict=True))
    records["passes"]["inventory"][4] ^= 1
    with pytest.raises(ValueError, match="inventory decisions"):
        recount(records)


def test_paired():
    always = [True] * 5120
    both = paired(always, always)
    assert both["delta"] == both["lower"] == 0
    one = paired(always, [False] * 80 + always[80:])
    assert one["better_blocks"] == 1 and one["repairs"] == 80 and one["lower"] == 0


def test_reject_bad_cosine_and_invalid_choice():
    frames = [{"count": 4, "index": i} for i in range(29)]
    row = [
        [0] * 6,
        [[list(range(29)), 3, 1, 0]],
        None,
        None,
        [4, 2, 3, 5, 6, 7, 8, 9, 10, 11],
    ]
    offsets = np.zeros((1, 29))
    assert ballot(row, frames, offsets)["cosine18"][1] == 1
    offsets[0, 3] = 0.01
    with pytest.raises(ValueError, match="cosine origin"):
        ballot(row, frames, offsets)
    row[1][0][2] = 9
    with pytest.raises(ValueError, match="menu positions"):
        ballot(row, frames, offsets)
