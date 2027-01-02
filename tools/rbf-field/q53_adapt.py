"""Q53 follow-up. A separate, opt-in passage adapter with set-valued predictions."""

import math
import re

import numpy as np
from q53_model import AUX, LABELS, NEG, features, predictions, stem, words
from scipy.special import softmax


def spans(text):
    return list(
        dict.fromkeys(s.strip() for s in re.split(r"(?<=[.!?;])\s+", text) if s.strip())
    )


def pair_features(p, h, vectors, w):
    # Only the premise, its own sentence windows and a single claim are visible.
    items = list(dict.fromkeys([p, *spans(p)]))
    a = np.stack([vectors[r] for r in items])
    b = np.stack([vectors[h]] * len(a))
    f = features(items, [h] * len(a), a, b)
    prob, sim = predictions(f, w)
    cos = f["cosine"][:, 0]
    j = 1 + int(cos[1:].argmax()) if len(items) > 1 else 0

    def cues(k):
        u, v = words(items[k]), words(h)
        x, y = [{stem(s) for s in t if s not in AUX | NEG} for t in [u, v]]
        d = len(x & y)
        novel = y - x
        return [
            cos[k],
            sim[k],
            *prob[k],
            d / max(1, len(y)),
            d / max(1, len(x)),
            len(novel),
            len(novel) / max(1, len(v)),
            np.log((len(u) + 1) / (len(v) + 1)),
            *f["text"][k, 8:18],
        ]

    return np.array(cues(0) + cues(j) + [cos[j] - cos[0], len(items)], float)


def fit_adapter(X, y):
    from scipy.optimize import minimize
    from scipy.special import logsumexp

    m = X.mean(0)
    sd = X.std(0)
    a = standard(X, {"center": m, "spread": sd})

    def obj(w):
        beta = w.reshape(a.shape[1], 3)
        s = a @ beta
        e = softmax(s, axis=1) - np.eye(3)[y]
        value = (logsumexp(s, axis=1) - s[np.arange(len(y)), y]).sum() + 12 * (w @ w)
        return value, (a.T @ e).ravel() + 24 * w

    opt = minimize(obj, np.zeros(a.shape[1] * 3), method="L-BFGS-B", jac=True)
    if not opt.success:
        raise ValueError("fit failed")
    return {"center": m, "spread": sd, "beta": opt.x.reshape(-1, 3)}


def standard(x, model):
    s = model["spread"]
    return np.where(s > 1e-6, np.clip((x - model["center"]) / s.clip(1e-6), -3, 3), 0.0)


def predict(x, model):
    return softmax(standard(x, model) @ model["beta"], axis=-1)


def calibrate(p, y):
    # One score per calibration passage for each class. No test ranks.
    floors = []
    for label in range(3):
        scores = np.sort(1 - p[y == label, label])
        if not len(scores):
            raise ValueError("missing calibration class")
        k = math.ceil(0.90 * (len(scores) + 1))
        floors.append(0.0 if k > len(scores) else 1 - scores[k - 1])
    return np.asarray(floors)


def explain(x, model):
    probs = predict(x, model)
    possible = [
        LABELS[i] for i, ok in enumerate(probs + 1e-12 >= model["floors"]) if ok
    ]
    return {
        "decision": possible[0] if len(possible) == 1 else "abstain",
        "candidates": possible,
        "scores": dict(zip(LABELS, probs.tolist(), strict=True)),
        "verified": False,
    }
