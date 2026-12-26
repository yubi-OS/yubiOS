"""Fit a reference-only role and grammar readout. No evaluation vectors or outcomes."""

import sys
from pathlib import Path

import numpy as np
from q53_data import HERE, save, sha
from q54_decoder import unit
from q55_data import embeddings
from q55_frames import PEOPLE, reference, render
from q55_variants import examples
from q55b_reference import pending_ref, training
from q56_lock import D
from q56_reference import references
from q56_select import ANCHOR, WEIGHT


def matrices(root, dest):
    cache = {}
    old = training()
    matched = references()
    manifest = {}
    for where, tag, texts in [
        (root, "ref", [render(r) for r in reference()]),
        (root, "aug", list(examples())),
        (root, "wide", pending_ref()),
        (dest, "matched", list(matched)),
    ]:
        vec, meta = embeddings(where, tag, texts)
        manifest.update(meta)
        cache.update(vec)
    if set(old) & set(matched):
        raise ValueError("duplicate references")
    all_rows = {**old, **matched}
    z = unit(np.stack([cache[s] for s in all_rows]))
    labels = np.array(
        [
            [int(r["actor"] == p) - int(r["recipient"] == p) for p in PEOPLE]
            for r in all_rows.values()
        ],
        dtype=float,
    )
    for r in all_rows.values():
        if (r["actor"] in PEOPLE[:8]) != (r["recipient"] in PEOPLE[:8]):
            raise ValueError("cross-group training row")
    signs = np.array([float(r["voice"] == "passive") - 0.5 for r in all_rows.values()])
    start = len(old)
    if not np.array_equal(
        labels[start::2], -labels[start + 1 :: 2]
    ) or not np.array_equal(signs[start::2], signs[start + 1 :: 2]):
        raise ValueError("unmatched directions")
    return z, labels, signs, start, manifest


def fit(root, dest):
    x, y, h, start, batches = matrices(root, dest)
    mean = x.mean(0)
    z = x - mean
    voice = np.linalg.solve(z.T @ z + 0.2 * np.eye(z.shape[1]), z.T @ (h - h.mean()))
    features = np.hstack([z, h[:, None] * z])
    diff = (features[start::2] - features[start + 1 :: 2]) * 0.5
    response = y[start::2]
    lhs = features.T @ features + 2 * (diff.T @ diff) + 0.05 * np.eye(features.shape[1])
    rhs = features.T @ y + 2 * (diff.T @ response)
    axes = np.linalg.solve(lhs, rhs)
    path = dest / "direction.npz"
    np.savez(
        path,
        people=PEOPLE,
        mean=mean,
        voice=voice,
        offset=h.mean(),
        axes=axes.reshape(2, 1024, len(PEOPLE)),
    )
    report = {
        "historical": start,
        "matched": len(x) - start,
        "pairs": len(diff),
        "batches": batches,
        "direction": sha(path),
        "weight": WEIGHT,
        "anchor": ANCHOR,
        "voice_penalty": 0.2,
        "role_penalty": 0.05,
        "code": {
            f: sha(HERE / f)
            for f in [
                "q56_fit.py",
                "q56_select.py",
                "q56_reference.py",
                "q56_lock.py",
                "q56_acquire.py",
                "q56_rank.py",
            ]
        },
        "inputs": {
            f: sha(D / f)
            for f in ["protocol.json", "history.json", "new-lock.json", "lists.json"]
        },
    }
    save(dest / "fit.json", report)
    print("Fitted", len(x), "references", report["direction"])


if __name__ == "__main__":
    fit(*map(Path, sys.argv[1:]))
