"""Refit the two axes on historical embeddings after each frozen SSM transform."""

import sys
from pathlib import Path

import numpy as np
from q48_data import digest, save
from q48_model import load
from q51_geometry import evaluate, frames
from q51_ontology import measure
from q51b_data import SPLIT, N, block
from q51b_model import OLD, D, factors
from q51b_train import history, train_axes


def prepare(old, root):
    x, p = history(old)
    _, ops, _ = frames(root)
    trained = {}
    for tag, op in ops.items():
        a = op(x)
        w = train_axes(a, p.reshape(2, -1, 2))
        np.save(root / f"axes-{tag}.npy", w)
        trained[tag] = digest(root / f"axes-{tag}.npy")
    assert trained["native"] == load(D / "model.json")["weights"]
    save(root / "stageFit.json", trained)
    save(root / "ontology.json", measure(old))
    assert load(root / "ontology.json") == load(OLD / "ontology.json")


def run(root):
    w = {}
    for tag, h in load(D / "stageFit.json").items():
        f = root / f"axes-{tag}.npy"
        assert h == digest(f)
        w[tag] = np.load(f)

    def axes(tag, x, k, e):
        return factors(x, k, e, w[tag])[0]

    for name, start, stop in [("primary", 0, SPLIT), ("replication", SPLIT, N)]:
        evaluate(root, (N, block), axes, start, stop)
        record = load(root / "geometry.json")["frames"]["native"]["proposal"]
        result = load(root / f"{name}.json")["diagnostics"]["fixedRoster"]
        for a, b in [("old", "base"), ("new", "factor"), ("direct", "direct")]:
            assert record[a] == result[b]["calls"]
        for f in ["stageRows", "geometry"]:
            (root / f"{f}.json").replace(root / f"{name}-{f}.json")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        prepare(*map(Path, sys.argv[1:]))
    else:
        run(Path(sys.argv[1]))
