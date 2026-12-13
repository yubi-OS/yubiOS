"""Q20. Select structural questions on a pair of native and powered spheres."""
import argparse
from pathlib import Path
import json
import re

import numpy as np
from scipy.spatial.distance import pdist
from scipy.special import logsumexp, softmax

from route import DATA, MODEL, class_scores, checked_vectors, digest, embed, load, normalize, project, validate
from selection import angular, challenge, datasets, walsh, write
from acquisition import HERE as ACQ, evidence_vectors, paired
from acquire_input import EXAMPLES, QUERIES

HERE = DATA / "direction"
PROBES = load(HERE / "probes.json")
NAMES = [p[0] for p in PROBES]
DRAWS = 9999


def receipt(raw):
    return dict(service="Cloudflare Workers AI", model=MODEL, pooling="cls", encoding="float32-le",
                inputs_sha256=digest((HERE / "probes.json").read_bytes()),
                shape=[len(PROBES), 1024], sha256=digest(raw))


def probe_bank():
    raw = (HERE / "probes.f32").read_bytes()
    if receipt(raw) != load(HERE / "receipt.json"):
        raise ValueError("mismatched probe bank")
    return checked_vectors(np.frombuffer(raw, dtype="<f4").reshape(-1,1024), len(PROBES))


def unit(v):
    norm = np.linalg.norm(v, axis=-1, keepdims=True)
    return np.divide(v, norm, out=np.zeros_like(v), where=norm > 1e-12)


def boltzmann(ref, labels, families, q, pair, tau):
    """Within-class conditional means and the surface gradient of log2(pB/pA)."""
    logits = (q @ ref.T - 1) / tau
    mean = np.zeros_like(q)
    z = []
    for j, family in enumerate(families):
        member = labels == family
        values = logits[:, member]
        z.append(logsumexp(values, axis=1) - np.log(member.sum()))
        sign = (pair[:, 1] == j).astype(float) - (pair[:, 0] == j)
        mean += sign[:, None] * (softmax(values, axis=1) @ ref[member])
    occupancy = softmax(np.column_stack(z), axis=1)
    tangent = mean - (q * mean).sum(1, keepdims=True) * q
    return occupancy, tangent / (tau * np.log(2))


def alignments(kernel, members):
    """Probe-to-family kernel-mean cosine. Self-pairs enter the class norm."""
    n = len(members)
    norm2 = np.diag(members.T @ kernel[:n,:n] @ members)
    scale = np.sqrt(np.maximum(np.diag(kernel)[n:,None] * norm2[None,:], 0))
    values = kernel[n:,:n] @ members
    return np.clip(np.divide(values, scale, out=np.zeros_like(values), where=scale>1e-10), -1, 1)


def direction(bank, labels, x, probes, reverse=False):
    """No query identifiers, query labels, property keys, or answers enter the policy."""
    n, t = len(bank), len(x)
    y = normalize(np.vstack((bank, x, probes)))
    charts, pcs, scale, _ = project(y, np.arange(len(y)) < n)
    families = np.unique(labels)
    membership = (labels[:,None] == families).astype(float)
    membership /= membership.sum(0)
    scores = class_scores(y[:n], y[n:n+t], labels, families)
    pair = np.argsort(-scores, axis=1, kind="stable")[:, :2]
    if reverse:
        pair = pair[:, ::-1]
    a, b = pair.T
    idx = np.arange(t)
    prior = np.log2(scores[idx,b]) - np.log2(scores[idx,a])
    mu = y[:n].mean(0)
    axes = np.linalg.svd(y[:n]-mu, full_matrices=False)[2][:8]
    use = np.r_[0:n, n+t:len(y)]
    tangent, signed, stats = [], [], {}
    for chart in ("native", "powered"):
        points = charts[chart]
        r, q, p = points[:n], points[n:n+t], points[n+t:]
        tau = .05 * np.median(pdist(r, "sqeuclidean")) / np.median(pdist(y[:n], "sqeuclidean"))
        occupancy, g = boltzmann(r, labels, families, q, pair, tau)
        # g is tangent, so only the norm of the projected probe is needed.
        denom = np.sqrt(np.maximum(0, 1-(q @ p.T)**2))
        dot = unit(g) @ p.T
        tangent.append(np.clip(np.divide(dot, denom, out=np.zeros_like(dot), where=denom>1e-7), -1, 1))
        coord = (points[use]-mu) @ axes.T
        signs = np.where(coord > np.median(coord[:n], axis=0), 1., -1.)
        kernels = list(walsh(signs @ signs.T))
        for start in [0,3]:
            triple = pcs[chart][use, start:start+3]
            kernels.append(angular(np.vstack((triple,triple)), len(triple)))
        cos = np.stack([alignments(k,membership) for k in kernels], axis=2)
        signed.append((cos[:,b].transpose(1,0,2) - cos[:,a].transpose(1,0,2)) / 2)
        stats[chart] = dict(occupancy=occupancy, gradient_norm=np.linalg.norm(g,axis=1),
                            tau=float(tau), log_odds=np.log2(occupancy[idx,b]/occupancy[idx,a]))
    geo = np.mean(tangent,axis=0)
    spectrum = np.mean(signed,axis=(0,3))
    weights = dict(full=(geo+spectrum)/2, native=tangent[0], powered=tangent[1],
                   geometry=geo, spectral=spectrum)
    return dict(pair=families[pair], prior=prior, weights=weights, axes=np.stack(signed,axis=2),
                stats=stats, families=families, scale=float(scale))


def select(w):
    order = np.argsort(w, axis=1, kind="stable")
    return np.column_stack((order[:,:2],order[:,-2:]))


def sealed(ids, result):
    selected = select(result["weights"]["full"])
    return [dict(id=key, candidates=c.tolist(), ask=[NAMES[k] for k in js])
            for key, c, js in zip(ids, result["pair"], selected, strict=True)]


def experiment():
    manifest = load(ACQ / "manifest.json")
    if manifest["examples_sha256"] != EXAMPLES or manifest["queries_sha256"] != digest(QUERIES.read_bytes()):
        raise ValueError("acquisition source changed")
    rows = [r for r in manifest["rows"] if "index" in r]
    if [r["index"] for r in rows] != list(range(len(rows))):
        raise ValueError("incorrect source order")
    bank, labels, _, _ = datasets()
    result = direction(bank, labels, evidence_vectors(), probe_bank())
    return rows, result, sealed([r["id"] for r in rows], result)
