"""Estimate availability, event identity and orientation from a single query."""

import heapq
import numpy as np
from scipy.special import expit
from scipy.optimize import minimize
from group_math import unit
from phase_math import channels

READERS = ("nearest", "mean", "native", "phase")
ORDERS = ("random", "small", "large", "disagree", "yield")
PAIRS = ("top", "reverse", "learn")
CUTS = {"both": (0, 1, 2), "noR": (0, 2), "noP": (0, 1), "gap": (0,)}


def logit(x, y):
    """Ridge logistic regression. Keep even one-class fits finite."""
    mu = x.mean(0)
    sd = x.std(0).clip(1e-8)
    z = np.column_stack((np.ones(len(x)), (x - mu) / sd))

    def objective(b):
        u = z @ b
        return np.logaddexp(0, u).sum() - y @ u + 0.5 * b @ b, z.T @ (expit(u) - y) + b

    out = minimize(objective, np.zeros(z.shape[1]), jac=True, method="L-BFGS-B")
    if not out.success:
        raise ArithmeticError(out.message)
    w = out.x[1:] / sd
    return np.r_[out.x[0] - w @ mu, w]


def predict(x, b):
    return expit(x @ b[1:] + b[0])


def read(model, x, bank):
    raw = (unit(x) @ unit(bank).reshape(-1, 1024).T).reshape(len(x), -1, 4)
    forms = raw.reshape(len(x), -1, 2)
    result = {"nearest": 100 * forms.max(2), "mean": 100 * forms.mean(2)}
    design = model.describe(x, bank)
    for k in ("native", "phase"):
        result[k] = model.logits(x, bank, k, design)[..., ::2].reshape(len(x), -1)
    return result, channels(raw)


def describe(scores, ch, visible):
    """Only visible events compete. Global IDs are used for receipt lookup."""
    ids = (np.asarray(visible)[:, None] * 2 + [0, 1]).ravel()
    selected = {k: s[:, ids] for k, s in scores.items()}
    votes = np.array([ids[s.argmax(1)] for s in selected.values()])
    out = {}
    for k, s in selected.items():
        rank = ids[np.argsort(-s, axis=1, kind="stable")]
        i = np.arange(len(s))
        a, b = rank[:, :2].T
        c = rank[i, ((rank // 2) != (a // 2)[:, None]).argmax(1)]
        f = scores[k]
        gap = f[i, a] - f[i, b]
        if (gap <= 1e-10).any():
            raise ValueError("ambiguous first proposal")
        # First two distinct events, each in the proposed orientation.
        u = np.column_stack((a, c))
        j = i[:, None]
        v = f[j, u]
        delta = v - f[j, u ^ 1]
        M, R, P = ch[j, u // 2].transpose(2, 0, 1)
        sign = 1 - 2 * (u % 2)
        role = np.stack((delta, sign * R, sign * P), 2)
        support = (votes[:, :, None] // 2 == u[None] // 2).mean(0)
        event = np.stack((v, v - v[:, ::-1], M, support), 2)
        presence = np.column_stack((event[:, 0], gap, M[:, 0] - M[:, 1]))
        out[k] = dict(
            first=a,
            second=b,
            other=c,
            gap=gap,
            role=role,
            event=event,
            presence=presence,
            agree=votes[0] == votes[2],
        )
    return out


def fit(z, truth, visible):
    present = np.isin(truth // 2, visible)
    hits = np.column_stack((z["first"], z["other"]))
    match = hits // 2 == truth[:, None] // 2
    a = logit(z["presence"], present)
    b = logit(z["event"][present].reshape(-1, 4), match[present].ravel())
    r = z["role"][match]
    ok = hits[match] == np.broadcast_to(truth[:, None], hits.shape)[match]

    # Reflect examples so the conditional direction law is exactly antisymmetric.
    def direction(cols):
        w = logit(np.r_[r, -r][:, cols], np.r_[ok, ~ok])
        w[0] = 0.0
        return w

    return dict(
        present=a, event=b, direction={k: direction(v) for k, v in CUTS.items()}
    )


def estimate(z, model, cut):
    p = predict(z["presence"], model["present"])
    e = predict(z["event"], model["event"])
    e = e / np.maximum(e.sum(1, keepdims=True), 1.0)
    r = predict(z["role"][:, :, CUTS[cut]], model["direction"][cut])
    t = p[:, None] * e
    return p, np.stack(
        [t[:, 0] * r[:, 0], t[:, 0] * (1 - r[:, 0]), t[:, 1] * r[:, 1]], 1
    )


def pair(z, q, mode):
    a = z["first"]
    b = {
        "top": z["second"],
        "reverse": a ^ 1,
        "learn": np.where(q[:, 1] >= q[:, 2], a ^ 1, z["other"]),
    }[mode]
    if not np.all((b == a ^ 1) | (b == z["other"])):
        raise ValueError("second candidate")
    return np.column_stack((a, b)), np.where(b == a ^ 1, q[:, 1], q[:, 2])


def priority(z, q, q2, order, available, survival):
    # The source has one true directed event. A refutation rules out only that claim.
    n = len(q)
    if order == "yield":
        return survival * np.column_stack(
            (available * q[:, 0], q2 / np.maximum(1 - q[:, 0], 1e-12))
        )
    rank = {
        "random": np.random.default_rng(4521).random(n),
        "small": -z["gap"],
        "large": z["gap"],
        "disagree": (~z["agree"]).astype(float),
    }[order]
    # Fixed orders exhaust first attempts before retries. Random ties are reproducible.
    r = (rank - rank.min()) / max(float(np.ptp(rank)), 1e-8)
    return np.column_stack((r + 2, r))


def acquire(candidates, values, ask, limit):
    """ask is the sole source access. Every logged response consumes one check."""
    if (
        limit < 0
        or candidates.shape != values.shape
        or candidates.shape[1] != 2
        or not np.isfinite(values).all()
    ):
        raise ValueError("schedule")
    if (candidates[:, 0] == candidates[:, 1]).any():
        raise ValueError("duplicate")
    tie = np.random.default_rng(4545).permutation(len(values))
    queue = [(-float(v), int(tie[i]), i, 0) for i, v in enumerate(values[:, 0])]
    heapq.heapify(queue)
    result = []
    while queue and len(result) < limit:
        _, t, i, j = heapq.heappop(queue)
        k = int(candidates[i, j])
        verdict = ask(i, k)
        if verdict not in ("yes", "no", "unknown", "conflict"):
            raise ValueError("reply")
        result.append((i, k, verdict))
        if verdict == "no" and j == 0:
            heapq.heappush(queue, (-float(values[i, 1]), t, i, 1))
    return result
