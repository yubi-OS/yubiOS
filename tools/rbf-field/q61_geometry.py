"""Retrospective order geometry. No companion report enters prediction."""

from collections import defaultdict

import numpy as np
from q54_decoder import unit
from q55_freeze import digest
from q61_sources import carrier


def compare_pair(x, y):
    """Two predicted slots and two observed standalone vectors in textual order."""
    a, b = unit(x)
    u, v = unit(y)
    diff = a - b
    baseline = u - v
    length = float(np.linalg.norm(diff))
    scale = float(np.linalg.norm(baseline))
    if scale < 1e-12:
        raise ValueError("coincident reference clauses")
    margin = float(diff @ baseline)
    oriented = margin / (length * scale) if length > 1e-12 else None
    return {
        "signed_cosine": oriented,
        "axis": oriented**2 if oriented is not None else None,
        "distance": length,
        "reference_distance": scale,
        "margin": margin,
    }


def report(rows, vectors):
    values = defaultdict(list)
    for row in rows:
        if len(row["gold"]) != 2:
            continue
        h = digest(row["text"])
        slices = tuple(digest(carrier(row["text"], *s)) for s in row["spans"])
        family = row["family"]
        x = np.stack([vectors[h + "/0"], vectors[h + "/1"]])
        y = np.stack([vectors[key] for key in slices])
        obs = compare_pair(x, y)
        for k in ("dual", family):
            values[k].append((tuple((family, s) for s in slices), h, obs))
    return {k: _summary(data, vectors) for k, data in values.items()}


def _summary(data, vectors):
    def mean(key):
        seq = [obs[key] for _, _, obs in data if obs[key] is not None]
        return float(np.mean(seq)) if seq else None

    index = {s: (h, o) for s, h, o in data}
    if len(data) != len(index):
        raise ValueError("repeated pair")
    movement = []
    both = 0
    for s, h, obs in data:
        if s[0] < s[1]:
            partner, other = index[s[::-1]]
            a, b = unit(np.stack([vectors[h], vectors[partner]]))
            movement.append(float(np.linalg.norm(a - b)))
            both += obs["margin"] > 1e-12 and other["margin"] > 1e-12
    if len(movement) * 2 != len(data):
        raise ValueError("missing reverse order")
    return {
        "rows": len(data),
        "pairs": len(movement),
        "closer_in_order": sum(obs["margin"] > 1e-12 for _, _, obs in data),
        "ties": sum(abs(obs["margin"]) <= 1e-12 for _, _, obs in data),
        "both_orders": both,
        "collapsed": sum(obs["axis"] is None for _, _, obs in data),
        "report_swap_distance": float(np.mean(movement)),
        **{k: mean(k) for k in data[0][2]},
    }
