"""Make and hash per-pair predictions before joining gold. No group IDs in the scorer."""

import hashlib
import sys
from pathlib import Path

import numpy as np
from q53_adapt import predict as adapter
from q53_data import HERE, load, save, sha
from q53_model import load_weights
from q54_data import TEST, audit, read, triplet
from q54_model import extract, score


def key(p, h):
    return hashlib.sha256((p + "\0" + h).encode()).hexdigest()


def models(old, root):
    fit = load(root / "fit.json")
    for k, v in fit["source"].items():
        assert sha(HERE / k) == v
    for k, v in fit["historical"].items():
        assert sha(old / k) == v
    result = {}
    for k, v in fit["weights"].items():
        f = root / (k + ".npz")
        assert sha(f) == v
        with np.load(f, allow_pickle=False) as data:
            result[k] = dict(data)
    with np.load(old / "adapter.npz", allow_pickle=False) as a:
        result["adapter"] = dict(a)
    return load_weights(old / "hybrid.npz"), result


def single(p, h, bank, hybrid, fits):
    f = extract(p, h, bank, hybrid)
    out = {"hybrid": f[2:5]}
    for k, w in fits.items():
        if k in ("adapter", "refit"):
            out[k] = adapter(f[:42], w)
        else:
            out[k] = score(f[: w["center"].size], w)
    return {k: v.tolist() for k, v in out.items()}


def run(old, root):
    hybrid, fits = models(old, root)
    panels = audit()
    records = {}
    batches = {}
    for name in TEST:
        bank = read(root, name)
        batch = [(p, h) for r in panels[name] for p, h in triplet(r)]
        for p, h in sorted(batch, key=lambda row: key(*row)):
            records[key(p, h)] = single(p, h, bank, hybrid, fits)
    for name in ("train", *TEST):
        for f in sorted(root.glob(name + "[0-9]*.f32")):
            batches[f.stem] = [sha(f.with_suffix(".json")), sha(f)]
    assert len(records) == 324
    save(root / "calls.json", records)
    save(
        root / "seal.json",
        {
            "fit": sha(root / "fit.json"),
            "inputs": batches,
            "model": "@cf/baai/bge-m3",
            "pooling": "cls",
            "width": 1024,
            "freeze": sha(HERE / "q54_freeze.py"),
            "calls": sha(root / "calls.json"),
        },
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
