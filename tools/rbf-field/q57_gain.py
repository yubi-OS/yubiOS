"""Query-time Q57. Numerical profiles and optional context vectors only.

No report ID, source string, true role, family, partner, ledger or event ID is
a feature. Source labels may enter fit() on the reference split only.
"""

import math
from collections import Counter
from itertools import combinations

import numpy as np
from q56_select import ANCHOR
from q57_data import note
from q57_partition import parity_conflict, partition


def unit(x):
    return x.astype(float) / np.linalg.norm(x.astype(float))


def profile(x, group, choice):
    i = choice["q56"]
    f = group["options"][i]["frame"]
    names = tuple(sorted((f["actor"], f["recipient"]))) if f else ()
    direction = 0 if not names else (1 if f["actor"] == names[0] else -1)
    best = {}
    if names:
        for j, o in enumerate(group["options"]):
            row = o["frame"]
            if sorted([row["actor"], row["recipient"]]) != list(names):
                raise ValueError("not a two-orientation list")
            sign = 1 if row["actor"] == names[0] else -1
            if sign not in best or choice["score"][j] > choice["score"][best[sign]]:
                best[sign] = j
    locked = len(best) != 2 or max(choice["cos"]) >= ANCHOR or not choice["gap"]
    return {
        "x": unit(x),
        "i": i,
        "f": f,
        "names": names,
        "sign": direction,
        "best": best,
        "locked": locked,
        "m": direction * (choice["gap"] or 0.0),
    }


def observation(r, stamp, copy, anchors):
    """Turn a purchased window into a time vector and a soft orientation cue."""
    if stamp is None or copy is None or not r["names"]:
        return None
    a, b = r["names"]
    # Signed copy evidence is noisy. A quotation is not a uniqueness rule.
    axis = sum(
        unit(anchors[note(name, kind)]) * sign
        for name, kind, sign in (
            (a, "outgoing", 1),
            (a, "incoming", -1),
            (b, "incoming", 1),
            (b, "outgoing", -1),
        )
    )
    return unit(stamp), float(unit(copy) @ axis)


def probability(z):
    return 1 / (1 + np.exp(-np.clip(z, -35, 35)))


def logistic(samples, penalty=4.0):
    """Small reference-fitted logistic regression with an unpenalized intercept."""
    x, y = zip(*samples)
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    if not 0 < y.sum() < len(y):
        raise ValueError("need both labels")
    center = x.mean(0)
    scale = np.maximum(x.std(0), 1e-6)
    a = np.column_stack([np.ones(len(y)), (x - center) / scale])
    w = np.zeros(a.shape[1])
    reg = np.diag([0] + [penalty] * (len(w) - 1))
    for _ in range(60):
        p = probability(a @ w)
        step = np.linalg.solve(
            a.T @ ((p * (1 - p))[:, None] * a) + reg, a.T @ (p - y) + reg @ w
        )
        w -= step
        if np.linalg.norm(step) < 1e-9:
            break
    v = w[1:] / scale
    return np.r_[w[0] - center @ v, v].tolist()


def predict(w, x):
    return float(w[0] + np.dot(w[1:], x))


def local_features(a, b):
    m, n = a["m"], b["m"]
    return [m * n, math.copysign(min(abs(m), abs(n)), m * n), abs(m + n), abs(m - n)]


def features(a, b):
    sim = float(a["x"] @ b["x"])
    f, g = a["f"], b["f"]
    fields = [
        int(bool(f and g and f[k] == g[k]))
        for k in ("verb", "item", "count", "negative")
    ]
    return [sim, sim**2, int(a["names"] == b["names"] != ()), *fields]


def cue_features(a, b, c, d):
    return [float(c[0] @ d[0]), c[1] * d[1], c[1] * b["m"] + d[1] * a["m"]]


def fit(pools, windows, gold):
    """Fit only from *reference* pools. Calibration selects intervention policy."""
    tasks = {
        k: []
        for k in (
            "id",
            "time",
            "comparable",
            "base",
            "vector",
            "context",
            "cue",
            "direction",
        )
    }
    for pool, notes, labels in zip(pools, windows, gold, strict=True):
        for a, c, r in zip(pool, notes, labels, strict=True):
            f = r["gold"]
            if not a["names"] or a["names"] != tuple(
                sorted((f["actor"], f["recipient"]))
            ):
                continue
            correct = f["actor"] == a["names"][0]
            # Symmetric sign calibration, both names exchange under reversal.
            for s, y in ((1, correct), (-1, not correct)):
                tasks["direction"].append(([s * a["m"]], y))
                if c:
                    tasks["cue"].append(([s * a["m"], s * c[1]], y))
        for i, j in combinations(range(len(pool)), 2):
            a, b = pool[i], pool[j]
            c, d = notes[i], notes[j]
            u, v = labels[i], labels[j]
            if u["unknown"] or v["unknown"]:
                continue
            x = features(a, b)
            same = u["event"] == v["event"]
            if all(r.get("family") != "dispute" for r in (u, v)):
                tasks["id"].append((x, same))
                if c and d:
                    tasks["time"].append((x + cue_features(a, b, c, d)[:1], same))
            related = u["scenario"] == v["scenario"]
            tasks["comparable"].append((x, related))
            if not related or not a["names"] or a["names"] != b["names"]:
                continue
            y = u["gold"]["actor"] == v["gold"]["actor"]
            z = local_features(a, b)
            tasks["base"].append((z, y))
            tasks["vector"].append((z + x[:2] + x[3:], y))
            if c and d:
                tasks["context"].append(
                    (z + x[:2] + x[3:] + cue_features(a, b, c, d), y)
                )
    return {k: logistic(v) for k, v in tasks.items()}


def message(kappa, other):
    if not -1 <= kappa <= 1:
        raise ValueError("invalid signed coupling")
    return 2 * math.atanh(np.clip(kappa * math.tanh(other / 2), -1 + 1e-15, 1 - 1e-15))


def shortlist(pool, depth=3):
    x = np.stack([r["x"] for r in pool])
    sim = x @ x.T
    np.fill_diagonal(sim, -np.inf)
    ranks = np.argsort(-sim, axis=1, kind="stable")[:, : min(depth, len(pool) - 1)]
    return sorted(
        {tuple(sorted((i, int(j)))) for i, row in enumerate(ranks) for j in row}
    )


def acquire(pool, edges, budget, rng=None):
    """Return indices to request. No inspection of windows until purchase."""
    if rng is not None:
        return sorted(int(i) for i in rng.permutation(len(pool))[:budget])
    quality = {}
    for i, j in edges:
        a, b = pool[i], pool[j]
        if (
            a["names"]
            and a["names"] == b["names"]
            and not np.array_equal(a["x"], b["x"])
        ):
            quality[i, j] = (min(abs(a["m"]), abs(b["m"])), -a["x"] @ b["x"])
    requests = []
    for edge in sorted(quality, key=quality.get):
        for ix in sorted(edge, key=lambda k: abs(pool[k]["m"])):
            if ix not in requests:
                requests.append(ix)
    requests.extend(
        sorted(set(range(len(pool))) - set(requests), key=lambda k: abs(pool[k]["m"]))
    )
    return sorted(requests[:budget])


def edge_scores(pool, notes, model, depth=3):
    """Identity and role parity have different labels and independent heads."""
    result = {}
    occurrences = Counter(r["x"].tobytes() for r in pool)
    for i, j in shortlist(pool, depth):
        a, b = pool[i], pool[j]
        c, d = notes[i], notes[j]
        x = features(a, b)
        z = local_features(a, b)
        h = cue_features(a, b, c, d) if c and d else []
        identity = predict(model["time" if h else "id"], x + h[:1])
        comparable = probability(predict(model["comparable"], x))
        delta = predict(
            model["context" if h else "vector"], z + x[:2] + x[3:] + h
        ) - predict(model["base"], z)
        can = (
            bool(x[2])
            and x[0] < 1 - 1e-12
            and occurrences[a["x"].tobytes()] == occurrences[b["x"].tobytes()] == 1
            and a["sign"]
            and b["sign"]
            and not (a["locked"] and b["locked"])
        )
        result[i, j] = {
            "link": float(probability(identity)),
            "related": float(comparable),
            "k": float(comparable * math.tanh(delta / 2)) if can else 0.0,
            "window": bool(h),
            "sim": x[0],
        }
    return result


def infer(pool, notes, model, edges, mode="soft", shrink=1.0, cut=0.5):
    n = len(pool)
    local = [r["i"] for r in pool]
    labels, debug = partition(
        n,
        {
            ij: math.log(max(e["link"], 1e-12) / max(1 - e["link"], 1e-12))
            - math.log(cut / (1 - cut))
            for ij, e in edges.items()
        },
    )
    L = [predict(model["direction"], [r["m"]]) for r in pool]

    def update(i, score):
        r = pool[i]
        if not r["locked"] and abs(score) > 1e-12:
            local[i] = r["best"][1 if score > 0 else -1]

    if mode == "local":
        for i, (r, note_) in enumerate(zip(pool, notes)):
            if note_:
                update(i, predict(model["cue"], [r["m"], note_[1]]))
        return local, labels, debug, []
    # Disjoint matching. Exclude duplicated copies as corroboration, avoid multi-hop votes.
    proposals = {}
    for (i, j), e in edges.items():
        k = e["k"] * shrink
        if not k or (mode == "identity" and labels[i] != labels[j]):
            continue
        if mode == "reuse":
            k = math.copysign(abs(k), L[i] * L[j])
        if mode == "hard":
            k = math.copysign(1.0, k)
        left = message(k, L[j])
        right = message(k, L[i])
        proposals[i, j] = (left, right, k)
    used = set()
    trace = []

    def priority(p):
        i, j = p
        return -abs(proposals[p][2]), -abs(L[i] - L[j])

    for i, j in sorted(proposals, key=priority):
        if i in used or j in used:
            continue
        a, b, k = proposals[i, j]
        if mode == "hard" and abs(abs(L[i]) - abs(L[j])) < 1e-12:
            continue
        update(i, L[i] + a)
        update(j, L[j] + b)
        trace.append([i, j, k, L[i], L[j], a, b])
        used.update((i, j))
    debug["parity_conflict"] = parity_conflict(
        n,
        {key: 1 if e["k"] > 0 else -1 for key, e in edges.items() if abs(e["k"]) > 0.5},
    )
    return local, labels, debug, trace
