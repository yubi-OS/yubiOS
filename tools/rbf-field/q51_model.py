"""Q51 single-observation margins. No truth, partner or receipt arguments."""

from pathlib import Path

import numpy as np
from scipy.special import softmax

D = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q51"
EPS = 1e-10
# Each feature negates under a slot exchange. Each gate is invariant.
ARMS = {
    "base": [],
    "sentence": [0],
    "schema": [1],
    "local": [2],
    "symmetric": [3],
    "context": list(range(12)),
    "free": list(range(12)),
    "shrink": list(range(12)),
    "matched": [12],
    "shuffle": list(range(12)),
    "projected": list(range(4)) + list(range(13, 17)),
}


def dot(x, y):
    return np.sum(x * y, -1)


def features(x, bank, means, receiver=False):
    """Vectorized singleton function. Keys per event: 4 neutral, 16 factorial."""
    if (
        bank.ndim != 3
        or not len(bank)
        or bank.shape[1] != 20
        or bank.shape[2] != x.shape[1]
    ):
        raise ValueError("missing role bank")
    n = len(x)
    k = bank[:, :4].reshape(len(bank), 2, 2, -1)
    g = (x @ k.reshape(-1, x.shape[1]).T).reshape(n, len(k), 2, 2)
    ev = g.max((2, 3))
    e = ev.argmax(1)
    valid = (ev >= ev.max(1, keepdims=True) - EPS).sum(1) == 1
    idx = np.arange(n)
    z = k[e]
    fac = bank[e, 4:].reshape(n, 2, 2, 4, -1)
    a = fac[:, :, 0].reshape(n, 8, -1)
    b = fac[:, :, 1].reshape(n, 8, -1)[:, np.arange(8) ^ 1]
    sa, sb = dot(x[:, None], a), dot(x[:, None], b)
    centers = (a + b) / 2
    pair = (sa + sb) / 2

    # Average tied endpoints for symmetric treatment in collapsed frames.
    def endpoint(keys, s):
        w = s >= s.max(1, keepdims=True) - EPS
        return np.einsum("ij,ijd->id", w / w.sum(1, keepdims=True), keys)

    if receiver:
        raw = g[idx, e].max(2)
        base = raw[:, 0] - raw[:, 1]
        d = z[:, 0, 1] - z[:, 1, 1]
    else:
        base = sa.max(1) - sb.max(1)
        d = endpoint(a, sa) - endpoint(b, sb)
    m = dot(x, d)
    h = dot(centers, d[:, None])
    w = softmax(120 * pair, axis=1)
    denom = dot(d, d)
    orth = pair - h * (m / denom.clip(EPS))[:, None]
    wp = softmax(120 * orth, axis=1)

    def shifted(weights, j):
        return dot(weights, h[:, np.arange(8) ^ j])

    r = softmax(120 * (pair.reshape(n, 2, 2, 2).mean((1, 2))), axis=1)
    f = np.column_stack(
        [
            d @ means.T,
            h[:, 4:].mean(1),
            dot(z.mean((1, 2)), d),
            h[:, :4].mean(1),
            dot(z[:, :, 0].mean(1), d),
            *[shifted(w, j) for j in (0, 1, 2, 4, 6)],
            dot(r, h.reshape(n, 2, 2, 2).mean((1, 2))),
            dot(w, h),
            *[shifted(wp, j) for j in (0, 1, 2, 4)],
        ]
    )
    reliability = np.clip((w.max(1) - 0.125) / 0.5, 0, 1)
    return {
        "event": e,
        "valid": valid,
        "base": base,
        "m": m,
        "f": f,
        "gate": reliability,
        "norm": np.sqrt(denom),
    }


def fit(pair_m, pair_f):
    target = pair_m.mean(1)
    out = {"base": []}
    for name, cols in ARMS.items():
        if not cols:
            continue
        t = (
            target
            if name != "shuffle"
            else np.random.default_rng(5109).permutation(target)
        )
        u = pair_f[:, :, cols]
        # Train both members independently against a common midpoint target.
        X = u.reshape(-1, len(cols))
        delta = u[:, 0] - u[:, 1]
        reg = 0 if name == "free" else 2
        penalty = 0.01 * np.trace(X.T @ X) / len(cols) + 1e-16
        mat = X.T @ X + reg * delta.T @ delta + penalty * np.eye(len(cols))
        out[name] = np.linalg.solve(mat, X.T @ t.repeat(2)).tolist()
    return out


def margin(feat, model, arm):
    if arm == "base":
        return feat["base"]
    b = feat["f"][:, ARMS[arm]] @ model[arm]
    if arm == "shrink":
        global_b = feat["f"][:, 0] * model["sentence"][0]
        b = global_b + feat["gate"] * (b - global_b)
    return feat["m"] - np.where(feat["norm"] > EPS, b, 0)


def slots(feat, m):
    return np.where(feat["valid"] & (abs(m) > EPS), 2 * feat["event"] + (m < 0), -1)


def schedule(rank, s, pool, checks):
    rows = sorted((int(j) for j in pool if s[j] >= 0), key=rank.__getitem__)
    used = {}
    queue = []
    for j in rows:
        t = int(s[j])
        queue.append((used.get(t, 0), j))
        used[t] = used.get(t, 0) + 1
    return [j for _, j in sorted(queue, key=lambda r: r[0])[:checks]]
