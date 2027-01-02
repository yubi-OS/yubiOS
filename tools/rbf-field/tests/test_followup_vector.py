"""Regression checks for downstream-only bare-vector fitting (OMN-273)."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import followup_vector as experiment
import followup_vector_worker as numeric


@pytest.fixture(scope="module")
def inputs():
    return experiment.checked()


def test_no_calibration_or_held_out_row_reaches_fit(inputs):
    packet, _, banks = inputs
    m, _, _ = experiment.committed()
    lock = experiment.read(experiment.OUT / "lock.json")
    held = {
        r["id"] for split in ("calibration", *experiment.HELD_OUT) for r in m[split]
    }
    assert not set(lock["development_ids"]) & held
    assert set(lock["stage_train_id_hash"].values()) == {
        experiment.digest(lock["development_ids"])
    }
    assert len(lock["stage_train_id_hash"]) == 26
    assert len(lock["development_ids"]) == 320
    assert len(lock["evaluation_ids"]) == 18
    assert not lock["overlap"]
    assert np.array_equal(packet["train"], banks["strict"][0])
    assert packet["signs"].shape == (320, 3)
    assert np.unique(packet["groups"]).size == 8
    assert set(packet) == {"train", "groups", "signs"}
    assert all(x.dtype.kind in "fi" for x in packet.values())


def test_neighbor_screen_excludes_entire_dyad(inputs):
    packet, _, _ = inputs
    w = experiment.load_arrays(experiment.OUT / "fit.npz")
    x = numeric.unit(packet["train"])
    for i, group in enumerate(packet["groups"]):
        assert w["neighbor"][i] == pytest.approx(
            np.max(x[packet["groups"] != group] @ x[i])
        )
    assert w["threshold"] == min(w["neighbor"])


def test_numeric_worker_single_row_invariance(inputs):
    _, q, banks = inputs
    model = experiment.model_inputs()
    for k, _ in banks.values():
        one = numeric.read_one(q[0], k, **model)
        group = numeric.predict(q[:3][::-1], bank=k, **model)
        experiment.verify_arrays(one, {key: x[-1] for key, x in group.items()})
        permuted = numeric.read_one(q[0], k[::-1], **model)
        assert np.array_equal(one["choice"], len(k) - 1 - permuted["choice"])
        assert np.allclose(one["cosine_delta"], permuted["cosine_delta"][:, ::-1])
    with pytest.raises(TypeError):
        numeric.read_one(q[0], k, **model, source="extra")


@pytest.mark.parametrize(
    "bad",
    [
        np.zeros(1024, dtype="<f4"),
        np.full(1024, np.nan, dtype="<f4"),
        np.ones(1024),
        np.ones(1, dtype="<f4"),
    ],
)
def test_malformed_packet_fails(bad):
    with pytest.raises(ValueError):
        numeric.unit(bad[None, :])


def test_differences_and_sender_receiver_recounts(inputs):
    _, q, banks = inputs
    evidence, _ = experiment.saved_choices()
    for arm, (keys, feedback) in banks.items():
        used = evidence[arm + "_used"]
        for stage, queries in (("direct", q), ("return", feedback[used])):
            prefix = arm + "_" + stage + "_"
            choices = evidence[prefix + "choice"]
            raw = numeric.unit(queries) @ numeric.unit(keys).T
            for j in range(3):
                arg = choices[:, j]
                assert np.allclose(
                    evidence[prefix + "cosine_delta"][:, j],
                    raw - raw[np.arange(len(raw)), arg, None],
                    rtol=0,
                    atol=1e-10,
                )
                assert np.array_equal(
                    arg, evidence[prefix + "score_delta"][:, j].argmax(1)
                )
        for key in ("choice", "eligible"):
            with pytest.raises(ValueError):
                experiment.verify_arrays(
                    evidence,
                    {
                        **evidence,
                        arm + "_direct_" + key: evidence[arm + "_direct_" + key][:-1],
                    },
                )
    with pytest.raises(ValueError):
        experiment.recount(
            {**evidence, "strict_direct_choice": evidence["strict_direct_choice"][:-1]}
        )


def test_eliminate_accidental_repairs_and_dropouts():
    other = {"name": "wrong"}
    ok = {"name": "correct"}
    t = experiment.event(ok, [other, ok], (0, 1), (0, 0))
    assert t["correct"] == t["accidental"] == 1
    assert t["faithful_correct"] == 0
    t = experiment.event(ok, [other], (0, None), (0, 0))
    assert t["return_withheld"] == t["unsupported_withheld"] == 1
    assert t["withheld"] == 0
    with pytest.raises(ValueError):
        experiment.event(ok, [other], (-1, None), (0, 0))


def test_full_refit_and_frozen_negative_results():
    scores = experiment.verify()
    for split, n, sign, native, learned in [
        ("test", 8, 4, 8, 6),
        ("preservation", 5, 3, 5, 5),
        ("replication", 5, 1, 4, 3),
        ("all", 18, 8, 17, 14),
    ]:
        d = scores[split]
        assert d["probe_ridge"]["order"] == sign
        assert d["strict_cosine"]["unsupported_wrong"] == n
        assert d["strict_cosine"]["faithful"] == n
        assert d["strict_cosine_screen"]["unsupported_withheld"] == n
        assert d["supplied_cosine"]["faithful_correct"] == native
        assert d["supplied_ridge"]["faithful_correct"] == learned
        for k, t in d.items():
            if k.startswith("probe_"):
                continue
            assert t["withheld"] + t["return_withheld"] + t["correct"] + t["wrong"] == n
            assert t["faithful_correct"] + t["accidental"] == t["correct"]
            assert t["selected"] - t["lost"] == t["faithful_correct"]
            assert (
                t["unsupported_wrong"] + t["unsupported_withheld"] == t["unsupported"]
            )
    r = scores["all"]["supplied_ridge"]
    assert (r["selected"], r["return_repairs"], r["return_harms"]) == (15, 0, 3)
    assert scores["all"]["supplied_permuted"]["faithful_correct"] == 14


def test_post_score_three_reversals_are_explained_by_position_penalty(inputs):
    """Attribute changes on the frozen original choices without reselecting a model."""
    _, queries, banks = inputs
    keys, feedback = banks["supplied"]
    e, _ = experiment.saved_choices()
    w = experiment.model_inputs()["weights"][:, :3]
    native, fields = 0, 1
    changed = []
    for i in range(len(queries)):
        c, rc = experiment.outcomes("supplied", e, i, False, native)
        j, rj = experiment.outcomes("supplied", e, i, False, fields)
        if (c, rc) == (j, rj):
            continue
        changed.append(i)
        v, winner, rival = (queries[i], c, j) if c != j else (feedback[j], c, rj)
        x = numeric.unit(v[None, :])[0]
        a, b = numeric.unit(keys[[winner, rival]])
        gap = x @ (a - b)
        penalties = 0.1 * (((a - x) @ w) ** 2 - ((b - x) @ w) ** 2)
        assert 0 < gap < penalties[0]
        assert penalties[1:].sum() < gap < penalties.sum()
    assert changed == [2, 4, 15]
