"""Q19. Select an evidence queue using only the original embeddings and availability."""
import argparse
import json
from math import comb
from pathlib import Path

import numpy as np
from scipy.stats import binomtest, rankdata

from acquire_input import HERE, QUERIES, EXAMPLES
from route import (MODEL, checked_vectors, class_scores, digest, embed, load, normalize,
                   project, validate)
from selection import (HERE as Q18, angular, challenge, datasets, features, predict,
                       walsh, write)

ARMS = ("native", "powered")
POLICIES = ("combined", "geometry", "spectral", "gap", "support")
BUDGET = 44


def class_alignment(gram, n, labels, winner):
    """Cosine to winner's kernel mean, including reference self-pairs."""
    result = np.zeros(len(winner))
    for label in np.unique(labels):
        members = np.flatnonzero(labels == label)
        rows = np.flatnonzero(winner == label) + n
        mean_sq = gram[np.ix_(members, members)].mean()
        if mean_sq <= 1e-14 or not len(rows):
            continue
        norm = np.sqrt(np.maximum(gram[rows, rows], 0) * mean_sq)
        cross = gram[np.ix_(rows, members)].mean(axis=1)
        result[rows-n] = np.divide(cross, norm, out=np.zeros_like(cross), where=norm > 1e-12)
    return np.clip(result, -1, 1)


def residuals(bank, labels, x):
    winners, values = features(bank, labels, x)
    n = len(bank)
    y = normalize(np.vstack([bank, x]))
    charts, pcs, _, _ = project(y, np.arange(len(y)) < n)
    mean = y[:n].mean(0)
    axes = np.linalg.svd(y[:n] - mean, full_matrices=False)[2][:8]
    spectral = np.empty((len(x), 2, 5))
    for j, arm in enumerate(ARMS):
        coords = (charts[arm] - mean) @ axes.T
        signs = np.where(coords > np.median(coords[:n], axis=0), 1., -1.)
        grams = [*walsh(signs @ signs.T)]
        for start in (0, 3):
            pc = pcs[arm][:, start:start+3]
            grams.append(angular(np.vstack([pc, pc]), len(pc)))
        for k, gram in enumerate(grams):
            spectral[:, j, k] = 1 - class_alignment(gram, n, labels, winners[:, j])
    return winners, values, spectral


def plan(bank, labels, x, available):
    """No query labels, evidence vectors or type metadata enter this function."""
    winners, values, spectral = residuals(bank, labels, x)
    mask = np.asarray(available, bool)
    if mask.shape != (len(x),):
        raise ValueError("one availability flag required per record")
    idx = np.flatnonzero(mask)
    model = load(Q18 / "model.json")
    if model["reference_sha256"] != digest(bank.tobytes()):
        raise ValueError("Q18 reference bank changed")
    geo = 1 - values[:, :, 1]
    raw = dict(geometry=geo.mean(1), spectral=spectral.mean((1, 2)), gap=-values[:, 0, 0],
               support=-predict(model["models"]["spectral"], values).max(1))
    priority = {key: rankdata(v[idx]) / max(1, len(idx)) for key, v in raw.items()}
    priority["combined"] = (priority["geometry"] + priority["spectral"]) / 2
    order = {key: idx[np.argsort(-priority[key], kind="stable")] for key in POLICIES}
    ranks = np.zeros((len(x), len(order)), dtype=int)
    for j, indices in enumerate(order.values()):
        ranks[indices, j] = np.arange(1, len(indices) + 1)
    details = []
    for i in range(len(x)):
        details.append(dict(original=winners[i].tolist(), geometry=geo[i].tolist(),
                            spectral=spectral[i].tolist(), native_gap=-float(raw["gap"][i]),
                            q18_support=-float(raw["support"][i]),
                            ranks=dict(zip(POLICIES, ranks[i].tolist())) if mask[i] else {}))
    return winners, order, details


def prepare():
    rows, x = challenge()
    bank, labels, _, _ = datasets()
    manifest = load(HERE / "manifest.json")
    if (manifest["queries_sha256"] != digest(QUERIES.read_bytes())
            or manifest["examples_sha256"] != EXAMPLES):
        raise ValueError("source mismatch")
    available = []
    for q, m in zip(rows, manifest["rows"], strict=True):
        if q["id"] != m["id"] or q["blocks"][0] != m["block"]:
            raise ValueError("query or block order mismatch")
        if "index" in m and m["index"] != sum(available):
            raise ValueError("evidence index mismatch")
        available.append("index" in m)
    winners, order, details = plan(bank, labels, x, available)
    queues = {k: [rows[i]["id"] for i in v] for k,v in order.items()}
    return rows, x, bank, labels, winners, order, details, queues
