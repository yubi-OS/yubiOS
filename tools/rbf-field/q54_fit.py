"""Fit on development only. No Q54 evaluation inputs required."""

import itertools
import sys
from pathlib import Path

import numpy as np
from q53_adapt import fit_adapter
from q53_data import HERE, save, sha
from q53_follow import read as history
from q53_follow import split
from q53_model import load_weights
from q54_data import panel, read, triplet
from q54_model import extract, fit, score


def design(rows, bank, hybrid):
    return np.stack(
        [[extract(p, h, bank, hybrid) for p, h in triplet(r)] for r in rows]
    )


def select(x):
    # Out-of-fold predictions on the independently written development triplets.
    # One member in six within each skill is held out along with its alternatives.
    trials = []
    hist = 156
    for ridge, rank, weight in itertools.product(
        (12.0, 48.0, 150.0), (0.5, 2.0), (2.0, 6.0, 16.0)
    ):
        oof = np.empty((72, 3, 3))
        kwargs = {"ridge": ridge, "rank": rank, "new_weight": weight}
        for fold in range(6):
            mask = np.arange(len(x)) % 6 == fold
            mask[:hist] = False
            oof[mask[hist:]] = score(x[mask], fit(x[~mask], **kwargs))
        accuracy = (oof.argmax(2) == np.arange(3)).mean()
        cost = -np.log(oof.diagonal(axis1=1, axis2=2)).mean()
        trials.append(
            {"config": kwargs, "accuracy": float(accuracy), "nll": float(cost)}
        )
    return min(trials, key=lambda row: row["nll"])["config"], trials


def run(old, root):
    hybrid = load_weights(old / "hybrid.npz")
    x = design([r for g in split() for r in g], history(old), hybrid)
    y = design(panel("train"), read(root, "train"), hybrid)
    a = np.concatenate([x, y])
    best, trials = select(a)
    print("development only", sorted(trials, key=lambda t: t["nll"])[:3])
    off = {**best, "rank": 0.0}
    models = {
        "contrast": fit(a, **best),
        "unpaired": fit(a, **off),
        "windows": fit(a[:, :, :42], **best),
        "history": fit(x, **best),
        "refit": fit_adapter(
            a[:, :, :42].reshape(-1, 42), np.tile(np.arange(3), len(a))
        ),
    }
    for name, w in models.items():
        np.savez(root / f"{name}.npz", **w)
    save(
        root / "fit.json",
        {
            "source": {
                f: sha(HERE / f)
                for f in ["q54_fit.py", "q54_model.py", "q54_data.py", "q54_train.json"]
            },
            "historical": {k: sha(old / k) for k in ("hybrid.npz", "adapter.npz")},
            "weights": {k: sha(root / f"{k}.npz") for k in models},
            "objective": "Minimum mean held-out negative log likelihood, 6 development folds. History always available.",
            "chosen": best,
            "trials": trials,
            "shape": a.shape,
        },
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
