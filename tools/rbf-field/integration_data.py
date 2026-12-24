"""Shared readers and frozen split definitions for the integrated review."""

import json, hashlib
from pathlib import Path
import numpy as np
from scipy.spatial.distance import pdist
from scipy.special import softmax
import condition as c

D = c.ROOT
OUT = D / "integration"


def get(path):
    return json.loads((D / path).read_text())


def save(name, x):
    def cast(v):
        if isinstance(v, np.ndarray):
            return v.tolist()
        if isinstance(v, np.generic):
            return v.item()
        raise TypeError(type(v))

    (OUT / name).write_text(
        json.dumps(x, default=cast, allow_nan=False, indent=2) + "\n"
    )


def occupations(reverse=False):
    occ = get("repair/occupations.json")["rows"]
    skills = get("transitions/skills.json")["rows"]
    raw = (D / "repair/vectors.f32").read_bytes()
    if hashlib.sha256(raw).hexdigest() != get("repair/receipt.json")["sha256"]:
        raise ValueError("title vector digest")
    if [v[0] for v in occ] != [v[0] for v in skills]:
        raise ValueError("order")
    codes = np.array([v[0].replace("-", "") for v in occ])
    bits = np.array(
        [list(v[1] + w[3]) for v, w in zip(skills, occ, strict=True)], float
    )
    train = np.array([v[2] >= 0 for v in occ]) ^ reverse
    return (
        np.frombuffer(raw, "<f4").reshape(len(occ), 1024),
        codes,
        bits,
        np.where(train)[0],
        np.where(~train)[0],
    )


def unit(x):
    norm = np.linalg.norm(x, axis=-1, keepdims=True)
    if not np.all(np.isfinite(norm) & (norm > 0)):
        raise ValueError("norm")
    return x / norm


def chart(x, ref, zca=False):
    pole = unit(x[ref].mean(0))
    h = x @ pole[:, None]
    if np.any(1 + h < 1e-12):
        raise ValueError("antipode")
    u = (x - h * pole) / (1 + h)
    if zca:
        a = u[ref] - u[ref].mean(0)
        _, s, v = np.linalg.svd(a, full_matrices=False)
        reg = (s * s).sum() / a.shape[1]
        u += ((u @ v.T) * (np.sqrt(reg / (s * s + reg)) - 1)) @ v
    u /= np.sqrt((u[ref] ** 2).sum(1).mean())
    r = (u * u).sum(1, keepdims=True)
    return (2 * u + (1 - r) * pole) / (1 + r)


def kernel(x, ref):
    return np.exp((x @ x.T - 1) * 4 / np.median(pdist(x[ref], "sqeuclidean")))


def known(K, paths, ref, test, audit=None):
    tree = {}
    for i in ref:
        p = paths[i]
        for j in range(1, len(p)):
            tree.setdefault(tuple(p[:j]), {}).setdefault(p[j], []).append(i)
    for branch in tree.values():
        for name, idx in branch.items():
            branch[name] = (idx, np.sqrt(K[np.ix_(idx, idx)].sum()))
    hits = 0
    for i in test:
        pred = ["Thing"]
        for j in range(1, len(paths[i]) - 1):
            choices = tree.get(tuple(pred))
            if not choices:
                break
            pred.append(
                max(
                    choices,
                    key=lambda name: K[i, choices[name][0]].sum() / choices[name][1],
                )
            )
        if audit is not None:
            audit.append((pred, pred == paths[i][:-1]))
        hits += pred == paths[i][:-1]
    return int(hits)
