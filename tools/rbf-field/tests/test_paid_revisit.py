"""Independent Python recount of the historical Q29–38 Node.js replay."""

import base64
import gzip
import json
from pathlib import Path

import numpy as np
import pytest

FIELD = Path(__file__).resolve().parents[3] / "papers/data/rbf-field"
DATA = FIELD / "revisit/paid"


def read(name):
    return gzip.decompress((DATA / name).read_bytes())


def unit(x):
    matrix = x.astype(np.float64)
    return matrix / np.linalg.norm(matrix, axis=-1, keepdims=True)


@pytest.mark.parametrize(
    "split,n,changed", [("original", 430, 117), ("reverse", 442, 126)]
)
def test_recount_choices(split, n, changed):
    panel = json.loads(read("decisions.json.gz"))[split]
    totals = json.loads((DATA / "results.json").read_bytes())[split]
    labels = np.asarray(panel["gold"])
    assert labels.shape == (n,)
    assert len(panel["eligible"]) == changed
    assert set(panel["schedules"]) == set(totals["schedules"])
    assert len(panel["schedules"]) == 12
    choices = 0
    for name, schedule in panel["schedules"].items():
        summary = totals["schedules"][name]
        y = labels[panel["eligible"]] if name.startswith("ratings_") else labels
        proof = schedule["proofs"]
        assert summary["n"] == len(proof) == len(y)
        assert summary["delivered"] is None and summary["fidelity"] is None
        assert sum(len(p["paid"]) for p in proof) == summary["fields"]
        assert sum(p["oracle"] is not None for p in proof) == summary["attainable"]
        assert (
            sum(t in p["prefix"] for t, p in zip(y, proof, strict=True))
            == summary["visited"]
        )
        assert set(schedule["choices"]) == set(summary["selections"])
        base = y == schedule["choices"]["title"]
        assert base.sum() == summary["initial"]
        for key, selected in schedule["choices"].items():
            row = summary["selections"][key]
            assert len(selected) == len(y)
            good = y == selected
            prior = y == schedule["choices"][row["comparison"]]
            assert row["correct"] == good.sum()
            assert row["paired"]["plus"] == (good & ~prior).sum()
            assert row["paired"]["minus"] == (~good & prior).sum()
            assert row["repairs"] == (good & ~base).sum()
            assert row["harms"] == (~good & base).sum()
            net = 100 * (good.sum() - base.sum()) / summary["charged"]
            assert abs(row["netPer100"] - net) < 5.01e-6
            choices += 1
    assert choices == 91


def test_independent_cosine_gaps():
    decisions = json.loads(read("decisions.json.gz"))
    x = unit(np.fromfile(FIELD / "repair/vectors.f32", dtype="<f4").reshape(872, 1024))
    views = []
    for k in (1, 2, 3):
        rows = json.loads((FIELD / f"allocation/view{k}.json").read_bytes())["f32le"]
        views.append(
            np.stack([np.frombuffer(base64.b64decode(r), dtype="<f4") for r in rows])
        )
    anchors = unit(np.stack(views))
    titles = []
    differences = []
    for split in ("original", "reverse"):
        panel = decisions[split]
        query, reference = x[panel["ids"]], x[panel["reference"]]
        scores = query @ reference.T
        titles.append((scores - scores.max(axis=1, keepdims=True)).ravel())
        ctr = (anchors @ reference.T).mean(axis=2, keepdims=True)
        differences.append(((anchors @ query.T) - ctr).ravel())
    for name, expected in (("cosine", titles), ("views", differences)):
        actual = np.frombuffer(read(f"{name}.f64.gz"), dtype="<f8")
        np.testing.assert_allclose(actual, np.concatenate(expected), rtol=0, atol=1e-13)
