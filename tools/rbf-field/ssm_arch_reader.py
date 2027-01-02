"""G5. Single-vector readouts. Opposite query vectors are evaluation-only."""

import numpy as np
from ssm_cross_route import Y, unit


def _vectors(value, shape):
    x = np.asarray(value, float)
    if (
        x.shape != shape
        or not np.isfinite(x).all()
        or np.any(np.linalg.norm(x, axis=-1) < 1e-10)
    ):
        raise ValueError("expected finite, nonzero aligned vectors")
    return unit(x)


def receiver(anchor):
    """Return a signed sender score from a pair of ordered reference vectors."""
    x = np.asarray(anchor, float)
    if x.ndim != 2 or x.shape[0] != 2 or x.shape[1] < 2:
        raise ValueError("supply one reference for each of two senders")
    d = np.subtract(*_vectors(x, x.shape))
    length = np.linalg.norm(d)
    if length < 1e-10:
        raise ValueError("indistinguishable references")

    def read(query):
        margin = float(_vectors(query, d.shape) @ d)
        return {
            "sender": int(margin < 0),
            "margin": margin,
            "tie_distance": abs(margin) / length,
            "verified": False,
        }

    return read


def _bank(q, a):
    """Fit inverse covariance using the reference midpoints alone."""
    delta = a[:, 0] - a[:, 1]
    middle = a.mean(1)
    z = q - middle.mean(0)
    d = delta.mean(0)
    u = middle - middle.mean(0)
    spread = float((u * u).sum())
    if spread <= 1e-15:
        raise ValueError("collapsed midpoints")
    # Covariance of midpoints plus ridge of their mean squared deviation.
    adjusted = d - u.T @ np.linalg.solve(u @ u.T + spread * np.eye(len(a)), u @ d)
    closest = np.argmin(((q[:, None, :] - middle) ** 2).sum(-1), axis=1)
    return {
        "mean": z @ d,
        "cov": z @ adjusted,
        "nearest": np.sum(q * delta[closest], axis=1),
    }


def read_batch(q, ref, anchors):
    """Rows are independent. No learned weights or test-set centering."""
    if np.ndim(q) != 2 or len(q) == 0:
        raise ValueError("expected query matrix")
    n, d = np.shape(q)
    x = _vectors(q, (n, d))
    k = _vectors(ref, (16, d))
    a = _vectors(anchors, (7, 2, d))
    direction = k.T @ Y / 8
    raw = x @ direction
    out = {
        "zero": raw,
        "offset": raw - (a[0] @ direction).mean(),
        "chord": x @ (a[0, 0] - a[0, 1]),
    }
    for name, ids in (
        ("p2", [0, 4]),
        ("mix2", [0, 1]),
        ("p4", [0, 4, 5, 6]),
        ("mix4", [0, 1, 2, 3]),
    ):
        for method, m in _bank(x, a[ids]).items():
            out[name + "_" + method] = m
    return out


def paired(score):
    m = np.asarray(score, float).reshape(-1, 2)
    if not np.isfinite(m).all() or not len(m):
        raise ValueError("invalid comparison")
    hit = (m < 0) == [False, True]
    return {
        "pairs": len(m),
        "both_correct": int(hit.all(1).sum()),
        "both_reversed": int((~hit).all(1).sum()),
        "same_sender": int((hit.sum(1) == 1).sum()),
        "individual_correct": int(hit.sum()),
        "ordered": int((m[:, 0] > m[:, 1]).sum()),
        "ties": int((m == 0).sum()),
    }


def paired_test(blocks):
    """Resample whole equally sized registries. Exact two-sided sign flip."""
    x = np.asarray(blocks, int)
    if (
        x.ndim != 2
        or x.shape[1] != 3
        or len(x) > 16
        or not len(x)
        or x[0, 2] <= 0
        or not np.all(x[:, 2] == x[0, 2])
    ):
        raise ValueError("expected up to sixteen equal blocks")
    changes = x[:, 1] - x[:, 0]
    signs = 1 - 2 * ((np.arange(1 << len(x))[:, None] >> np.arange(len(x))) & 1)
    obs = int(changes.sum())
    null = np.abs(signs @ changes)
    draws = np.random.default_rng(50159).choice(changes, size=(20000, len(x)))
    ci = np.quantile(draws.mean(1) / x[0, 2], [0.025, 0.975])
    return {
        "registry_counts": x.tolist(),
        "gain": obs,
        "interval": ci.tolist(),
        "two_sided": float((null >= abs(obs)).mean()),
        "pass_gain": bool(ci[0] > 0 and (null >= abs(obs)).mean() <= 0.05),
    }
