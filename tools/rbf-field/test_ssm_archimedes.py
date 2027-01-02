"""G5 receiver and public workflow checks. The numerical replay is separate."""

import json

import numpy as np
import pytest
import ssm
import ssm_arch_panel as panel
import ssm_archimedes as trial
from ssm_arch_flow import journals
from ssm_arch_history import ceiling, kernel
from ssm_arch_reader import paired, paired_test, read_batch, receiver
from ssm_cross_route import Y


def test_one_independent_observation():
    rng = np.random.default_rng(14)
    q, ref, anchors = [
        rng.normal(size=shape) for shape in [(30, 12), (16, 12), (7, 2, 12)]
    ]
    values = read_batch(q, ref, anchors)
    single = read_batch(q[:1], ref, anchors)
    for key, v in values.items():
        assert v[0] == pytest.approx(single[key][0])
    read = receiver(anchors[0])
    for x, score in zip(q, values["chord"], strict=True):
        assert read(x)["margin"] == pytest.approx(score)
        assert read(x)["verified"] is False
        assert receiver(anchors[0, ::-1])(x)["margin"] == pytest.approx(-score)


def test_reject_collapse_and_invalid_vectors():
    for pair in [[[1, 0], [2, 0]], [[0, 0], [1, 1]], [[1, 0], [np.nan, 1]]]:
        with pytest.raises(ValueError):
            receiver(pair)
    for q in [[0, 0], [np.inf, 1], [1]]:
        with pytest.raises(ValueError):
            receiver(np.eye(2))(q)


def test_ties_and_labels():
    assert receiver(np.eye(2))([1, 1])["sender"] == 0
    stats = paired([[0, -1], [-1, 0], [0, 0]])
    assert stats["both_correct"] == stats["both_reversed"] == stats["same_sender"] == 1
    assert stats["ties"] == 4
    assert ceiling(np.array([[1, 0], [2, 1], [1, 0], [0, 1]])) == 2


def test_resampling_and_null():
    assert paired_test([[0, 1, 1]] * 12)["two_sided"] == 2 / 4096
    assert paired_test([[1, 1, 2]] * 12)["two_sided"] == 1
    assert not paired_test([[1, 1, 2]] * 12)["pass_gain"]
    with pytest.raises(ValueError):
        paired_test([[0, 1, 2], [0, 1, 3]])


def test_no_reuse():
    rows = list(panel.generate())
    assert len(rows) == 24
    for r in rows:
        assert r["anchors"][0] not in r["receipts"]
        assert len(r["receipts"]) == 15
    assert sorted(np.concatenate(list(journals()))) == list(range(64))


def test_heat_contrast():
    for t in (0, 1 / 8, 1 / 2, 1, 2):
        op = kernel(t)
        assert np.allclose(op.sum(axis=1), 1)
        assert np.allclose(op @ Y, Y * np.exp(-2 * t))


def test_cli(tmp_path, capsys):
    paths = [tmp_path / f"{i}.f32" for i in range(3)]
    for i, p in enumerate(paths):
        np.eye(1, 1024, int(i > 0), dtype="<f4").tofile(p)
    paths[2].write_bytes(paths[0].read_bytes())
    args = ["archimedes", "--read", *map(str, paths)]
    ssm.main(args)
    result = json.loads(capsys.readouterr().out)
    assert result["sender"] == 1 and not result["verified"]
    paths[1].write_bytes(b"x")
    with pytest.raises(ValueError):
        ssm.main(args)
    with pytest.raises(SystemExit):
        ssm.main(["archimedes", "--exchange", "missing"])


def test_public_replay():
    assert len(trial.public()) == 24
    r = trial._load("primary-originals")
    r["readers"]["offset"]["pairs"] += 1
    with pytest.raises(ValueError):
        trial._validate_metrics(r)
