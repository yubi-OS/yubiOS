"""OMN-273 numeric worker. No text, IDs, prior choices or evaluation labels."""

import hashlib
import sys

import numpy as np


def unit(x):
    if x.ndim != 2 or x.shape[1] != 1024 or x.dtype != np.dtype("<f4"):
        raise ValueError("expected CLS float32 vectors")
    x = x.astype(np.float64)
    norm = np.linalg.norm(x, axis=1, keepdims=True)
    if not np.all(np.isfinite(norm) & (norm > 0)):
        raise ValueError("nonfinite or empty vector")
    return x / norm


def fit(train, signs, groups):
    x = unit(train)
    if (
        signs.shape != (len(x), 3)
        or groups.shape != (len(x),)
        or not np.isin(signs, [-1, 1]).all()
        or len(np.unique(groups)) < 2
    ):
        raise ValueError("invalid training targets or groups")
    other = groups[:, None] != groups[None, :]
    neighbor = np.where(other, x @ x.T, -np.inf).max(axis=1)
    perm = np.random.Generator(np.random.PCG64(273)).permutation(len(x))
    y = np.column_stack((signs, signs[perm]))
    xc, yc = x - x.mean(0), y - y.mean(0)
    w = xc.T @ np.linalg.solve(xc @ xc.T + 0.1 * np.eye(len(x)), yc)
    return {
        "weights": w,
        "bias": y.mean(0) - x.mean(0) @ w,
        "majority": np.where(signs.sum(0) >= 0, 1, -1),
        "threshold": np.asarray(neighbor.min()),
        "neighbor": neighbor,
        "permutation": perm,
    }


def read_one(vector, bank, weights, bias, majority, threshold):
    """All controls take the same vector and keys. Ties use the first key."""
    x = unit(vector[None, :])[0]
    k = unit(bank)
    fields = x @ weights + bias
    difference = ((k - x) @ weights).reshape(len(k), 2, 3)
    cosine = k @ x
    scores = np.vstack((cosine, cosine - 0.1 * (difference**2).sum(axis=2).T))
    chosen = scores.argmax(axis=1)
    return {
        "probes": np.vstack((majority, fields.reshape(2, 3))),
        "choice": chosen,
        "eligible": np.asarray(cosine.max() >= threshold),
        "peak": np.asarray(cosine.max()),
        "score_delta": scores - scores[np.arange(3), chosen, None],
        "cosine_delta": cosine - cosine[chosen, None],
    }


def predict(queries, **model):
    rows = [read_one(x, **model) for x in queries]
    return {k: np.stack([r[k] for r in rows]) for k in rows[0]}


if __name__ == "__main__":
    command = {"fit": fit, "predict": predict}[sys.argv[1]]
    with np.load("packet.npz", allow_pickle=False) as data:
        packet = dict(data)
    result = command(**packet)
    for key, value in packet.items():
        result["read_" + key] = hashlib.sha256(value.tobytes()).hexdigest()
    np.savez_compressed("result.npz", **result)
