"""Regress the registered design, including the failures and negative controls."""

import sys
from copy import deepcopy
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import isolation_audit as audit
import isolation_reader as reader
import isolation_run as run
from isolation_panel import POST, ROOT, packets, read
from ssm_partitions import HELD_OUT, check_fit_inputs, digest, freeze


@pytest.fixture(scope="module")
def sealed():
    return run.committed()


@pytest.mark.parametrize(
    "field", ["names", "verbs", "authors", "variant", "cluster", "template", "text"]
)
def test_cross_partition_collision(sealed, field):
    m = deepcopy(sealed[0])
    m["test"][0][field] = m["train"][0][field]
    with pytest.raises(ValueError):
        freeze(m)


def test_ancestry(sealed):
    m, g, l = sealed
    dev, verified = packets(m, g, l)
    assert len(m["stages"]) == 26
    assert set(verified["inputs_sha256"]) == set(m["stages"])
    log = read(ROOT / "fit.json")
    assert set(dev) == {"train", "calibration"}
    assert [len(dev[k]) for k in dev] == [320, 1]
    for k in dev:
        assert digest(dev[k]) == log[k] == l["release"][k]
    assert verified == run.check_weights()["inputs"]
    for stage, ids in m["stages"].items():
        assert ids == log["consumed"]["train"] + (
            log["consumed"]["calibration"] if stage in POST else []
        )
    for split in HELD_OUT:
        assert all(
            set(ids).isdisjoint(r["id"] for r in m[split])
            for ids in m["stages"].values()
        )


def test_every_stage_rejects_bad_packet(sealed):
    m, _, l = sealed
    index = {
        r["id"]: {k: r[k] for k in ("id", "text")}
        for s in ("train", "calibration")
        for r in m[s]
    }
    reg = {k: [index[i] for i in ids] for k, ids in m["stages"].items()}
    for stage, rows in reg.items():
        for bad in [
            rows[::-1],
            rows[:-1],
            [{"id": m["replication"][0]["id"], "text": rows[0]["text"]}, *rows[1:]],
        ]:
            with pytest.raises(ValueError):
                check_fit_inputs(m, l["assignments"], {**reg, stage: bad})


def test_no_embedded_targets(sealed):
    m = sealed[0]
    worker = (run.TOOLS / "isolation_reader.py").read_text().casefold()
    for s in HELD_OUT:
        for r in m[s]:
            assert all(word.casefold() not in worker for word in r["names"])
            assert r["text"].casefold() not in worker
    with pytest.raises(ValueError):
        reader.train({"train": [], "calibration": [], "test": []}, None, None)


def test_geometry_and_membership():
    with np.load(ROOT / "fit.npz", allow_pickle=False) as w:
        x = w["native"]
        pole = w["pole"]
        restored = reader.lens(w["lensed"], pole, 1 / w["power"])
        np.testing.assert_allclose(restored, x, atol=2e-12)
        np.testing.assert_allclose(np.linalg.norm(w["lensed"], axis=1), 1)
        np.testing.assert_allclose(w["prior"].sum(0), np.ones(4))
        assert w["focus"].shape == (1024, 4)
        assert float(w["blend"]) == 0
        assert np.all(w["targets"][:, 2] == 1)
        assert np.allclose(
            w["ridge"],
            np.linalg.solve(x.T @ x + 0.25 * np.eye(1024), x.T @ w["targets"]),
            atol=1e-9,
        )


def test_single_observation_and_permutation():
    rows = run.observations()
    stored = read(ROOT / "choices.json")
    run.compare(run.predict(rows[::-1]), stored[::-1])
    run.compare(run.predict(rows[8:9]), stored[8:9])
    with np.load(ROOT / "fit.npz", allow_pickle=False) as weights:
        assert reader.infer(dict(weights), "The ledger is empty.")["return"] is None


def test_failed_cases_are_preserved():
    trace = read(ROOT / "choices.json")
    stats = run.recount(trace)
    assert stats == read(ROOT / "scores.json")
    for s, n, hits in zip(HELD_OUT, [8, 5, 5], [8, 0, 5], strict=True):
        r = stats[s]
        assert r["offered"] == r["faithful"] == n
        assert r["direct"]["correct"] == r["returned"]["correct"] == hits
        assert r["returned"]["unsupported"] == n
        assert r["faithful_wrong"] == n - hits
        assert r["q65e_returned"]["correct"] == 0
        assert r["q65e_returned"]["abstained"] + r["q65e_returned"]["failed"] == n
    with pytest.raises(ValueError):
        run.recount(trace[:-1])
    corrupted = deepcopy(trace)
    corrupted[0]["direct"]["index"] = -1
    with pytest.raises(ValueError):
        run.compare(corrupted, trace)


def test_diagnostics_never_change_the_score():
    result = audit.audit()
    run.compare(result, read(ROOT / "audit.json"))
    assert result["post_score"] and not result["used_for_decision"]
    assert sum(r["ridge_sign"] for r in result["by_split"].values()) == 18
    assert sum(r["cloud_target_preferred"] for r in result["by_split"].values()) == 17
    assert result["by_split"]["preservation"]["occupancy_sign"] == 0
