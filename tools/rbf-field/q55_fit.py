"""Reference-only linear maps on full centered unit vectors."""

import sys
from pathlib import Path

import numpy as np
from q53_data import HERE, load, rows, save, sha, vectors
from q54_data import D as Q54
from q54_decoder import split, unit
from q55_data import embeddings
from q55_frames import VALUES, reference, render
from q55_generate import NAMES
from q55_language import archive
from q55_variants import examples


def ridge(x, y, alpha):
    z = unit(x)
    if y.ndim != 2 or len(z) != len(y) or not np.isfinite(y).all() or alpha <= 0:
        raise ValueError("invalid reference data")
    mu = z.mean(0)
    a = z - mu
    offset = y.mean(0)
    w = np.linalg.solve(a.T @ a + alpha * np.eye(a.shape[1]), a.T @ (y - offset))
    return {"weights": w, "mean": mu, "offset": offset}


def run(old, prior, root):
    if (
        sha(HERE / "q54_feedback.py")
        != "f01208b40947992b1b629d0d9b365e12e90953b949b3564899f9d6d4597e8ed3"
    ):
        raise ValueError("selector changed")
    assert (
        sha(prior / "decoder.npz")
        == load(Q54 / "decoder-results.json")["files"]["decoder.npz"]
    )
    records = {render(r): r for r in reference()}
    aux = examples()
    ref, first = embeddings(root, "ref", list(records))
    extra, second = embeddings(root, "aug", list(aux))
    assert not set(records) & set(aux)
    records.update(aux)
    ref.update(extra)
    samples = np.stack(list(ref.values()))
    targets = np.stack(
        [
            np.array(
                [
                    row[name] == val
                    for name, options in zip(NAMES, VALUES, strict=True)
                    for val in options
                ],
                float,
            )
            for row in records.values()
        ]
    )
    event = ridge(samples, targets, 0.08)
    historical = archive(old, prior)
    assert list(historical) == load(root / "language.json")
    training, _ = split(rows(old))
    sick = vectors(old, "s")
    sources = [
        samples,
        np.stack(list(historical.values())),
        np.stack([sick[s] for s in training]),
    ]
    labels = np.repeat(np.eye(3), [len(x) for x in sources], axis=0)
    route = ridge(np.vstack(sources), labels, 0.5)
    np.savez(
        root / "event.npz",
        **{
            f"{name}_{k}": v
            for name, d in [("event", event), ("route", route)]
            for k, v in d.items()
        },
    )
    save(
        root / "fit.json",
        {
            "counts": list(map(len, sources)),
            "batches": {**first, **second},
            "code": {
                n: sha(HERE / n)
                for n in (
                    "q55_generate.py",
                    "q55_fit.py",
                    "q55_frames.py",
                    "q55_variants.py",
                    "q55_language.py",
                    "q54_feedback.py",
                    "q54_decoder.py",
                )
            },
            "models": {
                k: sha(root / k) for k in ("event.npz", "language.npz", "decoder.npz")
            },
            "historical_inventory": sha(root / "language.json"),
        },
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
