"""Post-lock scoring and paired geometric controls. Data layout follows axis_data.rows."""

import json
import sys
from pathlib import Path

import numpy as np
from axis_data import FROZEN, OUT, N, digest, encode, rows

EPS = 1e-10
CUTOFF = [0.0125, 0.9875]


def norm(x):
    return np.linalg.norm(x, axis=-1)


def unit(x):
    return x / norm(x).clip(EPS)[..., None]


def dot(x, y):
    return np.sum(x * y, axis=-1)


def compare(a, b):
    a, b = np.broadcast_arrays(a, b)
    valid = (norm(a) > EPS) & (norm(b) > EPS)
    z = dot(unit(a), unit(b))[valid].clip(-1, 1)
    # Retain counts of undefined comparisons rather than manufacturing a cosine.
    return {
        "n": int(valid.size),
        "defined": int(valid.sum()),
        "negative": int((z < -EPS).sum()),
        "mean": float(z.mean()) if z.size else None,
        "square": float((z * z).mean()) if z.size else None,
    }


def components(cells):
    # Last three axes are direction, actor position and embedding coordinate.
    pos = cells[..., 0, :, :]
    neg = cells[..., 1, :, :]
    f, l = np.moveaxis(pos - neg, -2, 0)
    return (f + l) / 4, (f - l) / 4, ((pos + neg)[..., 0, :] - (pos + neg)[..., 1, :]) / 4


def planes(a, b):
    # Lower and upper squared principal cosines for spans of (order, pointer).
    # Admit both dimensions only if each column contributes a nonzero residual.
    def base(x):
        p = unit(x[0])
        r = x[1] - dot(p, x[1])[..., None] * p
        return np.stack((p, unit(r)), axis=-2), (norm(r) > EPS) & (norm(x[0]) > EPS)

    x, i = base(a)
    y, j = base(b)
    cs = np.linalg.svd((x @ y.swapaxes(-2, -1))[i & j], compute_uv=False) ** 2
    return {
        "valid": len(cs),
        "high": float(cs[:, 0].mean()) if cs.size else None,
        "low": float(cs[:, 1].mean()) if cs.size else None,
    }


def geometry(data, j):
    cube = data[:, 22:].reshape(5, 2, 2, 2, 2, 2, -1)[:, j]
    raw = cube[:, 0] - cube[:, 1]
    f = raw[:, :, :, 0]
    l = raw[:, :, :, 1]
    alignment = compare(f, l)

    def power(x):
        return float(np.sum(x * x))

    share = power(f - l) / (power(f - l) + power(f + l))
    # [event, opening, voice, direction, actor-last, coordinate]
    q = components(cube.transpose(0, 2, 3, 1, 4, 5))
    ref = data[:, 6:22].reshape(5, 2, 2, 2, 2, -1)[:, j]
    r = components(ref.transpose(0, 2, 1, 3, 4)[:, None])
    bare = (data[:, 4] - data[:, 5])[:, None, None]
    neutral = (data[:, :2] - data[:, 2:4]).mean(1)[:, None, None]
    records = {
        "order": alignment,
        "oddShare": share,
        "bare": compare(q[1], bare),
        "firstBare": compare(f, bare),
        "lastBare": compare(l, bare),
        "neutral": compare(q[0], neutral),
        "roleOrder": compare(q[0], q[1]),
        "rolePointer": compare(q[0], q[2]),
        "plane": planes(q[1:], r[1:]),
        "wrongPlane": planes(q[1:], tuple(np.roll(z, 1, 0) for z in r[1:])),
    }
    for label, a, b in zip(["role", "roster", "pointer"], q, r, strict=True):
        records[label] = {
            "length": float(norm(a).mean()),
            "reference": compare(a, b),
            "differentEvent": compare(a, np.roll(b, 1, 0)),
            "otherVoice": compare(a, b[:, :, ::-1]),
            "voice": compare(a[:, :, 0], a[:, :, 1]),
            "opening": compare(a[:, 0], a[:, 1]),
        }
    return records


def tally(pred):
    p = pred.reshape(5, 2, 2, 2, 2)
    expected = np.arange(10).reshape(5, 2, 1, 1, 1)
    correct = p == expected
    valid = (p // 2 == expected // 2).all(1)
    same = (p[:, 0] == p[:, 1]) & valid
    both = correct.all(1)
    swap = (~correct).all(1) & valid
    assert int(same.sum() + both.sum() + swap.sum()) == int(valid.sum())
    return {
        "hits": int(correct.sum()),
        "eventHits": int((p // 2 == expected // 2).sum()),
        "ties": int((p < 0).sum()),
        "complete": int(both.sum()),
        "collapse": int(same.sum()),
        "swap": int(swap.sum()),
        "other": int((~valid).sum()),
        "cells": correct.sum(axis=(0, 1, 2)).tolist(),
    }


def interval(v, idx):
    return [float(v.mean()), *np.quantile(v[idx].mean(axis=1), CUTOFF).tolist()]


def summarize(blocks, idx):
    def get(*path):
        values = blocks
        for key in path:
            values = [a[key] for a in values]
        return np.array(values)

    geo = {}
    for key in blocks[0]["geometry"]:
        values = get("geometry", key)
        if key == "oddShare":
            geo[key] = interval(values, idx)
        elif key in ["plane", "wrongPlane"]:
            geo[key] = {k: float(get("geometry", key, k).mean()) for k in ["low", "high"]}
            geo[key]["valid"] = int(get("geometry", key, "valid").sum())
        elif key in ["role", "roster", "pointer"]:
            geo[key] = {"length": float(get("geometry", key, "length").mean())}
            for sub in values[0]:
                if sub != "length":
                    geo[key][sub] = pool(get("geometry", key, sub), idx)
        else:
            geo[key] = pool(values, idx)
    totals = {}
    for name in blocks[0]["arms"]:
        t = {k: get("arms", name, k).sum(0).tolist() for k in blocks[0]["arms"][name]}
        h = get("arms", name, "hits")
        t.update(
            accuracy=interval(h / 80, idx),
            both=interval(get("arms", name, "complete") / 40, idx),
            versusFull=interval((h - get("arms", "full", "hits")) / 80, idx),
        )
        totals[name] = t
    return {"geometry": geo, "arms": totals}


def pool(rows, idx):
    count = np.array([z["defined"] for z in rows])

    def metric(key):
        sums = np.array([z[key] or 0.0 for z in rows]) * count
        samples = sums[idx].sum(1) / count[idx].sum(1)
        return [float(sums.sum() / count.sum()), *np.quantile(samples, CUTOFF).tolist()]

    return {
        "n": sum(z["n"] for z in rows),
        "defined": int(count.sum()),
        "negative": sum(z["negative"] for z in rows),
        "mean": metric("mean"),
        "square": metric("square"),
    }


def audit(root):
    lock = json.loads((OUT / "frozen.json").read_text())
    assert digest((root / "calls.npz").read_bytes()) == lock["calls"]
    assert digest((root / "maps.npz").read_bytes()) == FROZEN == lock["maps"]
    votes = np.load(root / "calls.npz")
    blocks = {"former": [], "repeat": []}
    # Count collisions over all reference and probe rows.
    unique = set()
    for i in range(N):
        raw = (root / f"{i}.f32").read_bytes()
        assert digest(raw) == lock["inputs"][i]
        assert (root / f"{i}.json").read_bytes() == encode(rows(i))
        x = np.frombuffer(raw, dtype="<f4").reshape(-1, 1024)
        assert np.isfinite(x).all() and np.min(norm(x)) > EPS
        unique.update(digest(a.tobytes()) for a in x)
        data = unit(x.reshape(5, 54, 1024).astype(float))
        for j, panel in enumerate(blocks):
            tag = f"{i}_{panel}_"
            arms = {
                k[len(tag) :]: tally(votes[k])
                for k in votes
                if k.startswith(tag) and not k.endswith("margin")
            }
            blocks[panel].append({"geometry": geometry(data, j), "arms": arms})
    rng = np.random.default_rng(49504)
    ix = rng.integers(N, size=(20000, N))
    oldix = rng.integers(N, size=ix.shape)
    results = {k: summarize(v, ix) for k, v in blocks.items()}
    old = json.loads((OUT / "historical.json").read_text())
    replication = {}
    for label in ("alignment", "accuracy"):
        previous = np.array(old[label])

        def measure(b, key=label):
            if key == "accuracy":
                return b["arms"]["full"]["hits"] / 80
            assert b["geometry"]["order"]["defined"] == 20
            return b["geometry"]["order"]["square"]

        f, r = [np.array([measure(b) for b in v]) for v in blocks.values()]
        delta = f[ix].mean(1) - previous[oldix].mean(1)
        avg, lo, hi = interval(f, ix)
        replication[label] = {
            "previous": previous.mean(),
            "fresh": [avg, lo, hi],
            "oldPointInside": bool(lo <= previous.mean() <= hi),
            "withinTolerance": bool(
                lo > 0.98 if label == "alignment" else lo >= 0.48 and hi <= 0.52
            ),
            "independentDifference": [
                float(f.mean() - previous.mean()),
                *np.quantile(delta, CUTOFF).tolist(),
            ],
            "repeatMinusFormer": interval(r - f, ix),
        }
    results.update(replication=replication, uniqueVectors=len(unique))
    return {"blocks": blocks, "results": results}


if __name__ == "__main__":
    for name, obj in audit(Path(sys.argv[1])).items():
        dest = OUT / (name + ".json")
        payload = encode(obj)
        if "--write" in sys.argv:
            dest.write_bytes(payload)
        else:
            assert dest.read_bytes() == payload
        print(name, len(payload), digest(payload))
