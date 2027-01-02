"""Q54 pair-local evidence contrasts. Inference requires one premise and one claim."""

import itertools
import re

import numpy as np
from q53_adapt import pair_features, spans, standard
from q53_model import AUX, LABELS, NEG, OPPOSITE, stem, unit, words
from scipy.special import expit, logsumexp, softmax

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]
NUM = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
    "twenty",
]
OPP = OPPOSITE + [
    s.split("/")
    for s in [
        "higher/lower",
        "longer/shorter",
        "small/large",
        "taller/shorter",
        "early/late",
        "permitted/forbidden",
        "allowed/banned",
        "possible/impossible",
        "allowed/prohibited",
        "inside/beyond",
        "present/absent",
        "earlier/later",
        "pass/fail",
        "paid/free",
        "free/charged",
        "locked/unlocked",
        "include/exclude",
        "valid/invalid",
        "legal/illegal",
        "positive/negative",
        "approved/denied",
        "sent/received",
        "gave/received",
        "accept/refuse",
        "grant/deny",
        "front/back",
        "left/right",
        "top/bottom",
        "upper/lower",
        "above/under",
        "before/following",
        "starts/ends",
        "precedes/follows",
        "required/optional",
        "mandatory/optional",
        "available/unavailable",
        "positive/negative",
        "less/greater",
        "increase/reduce",
        "allow/forbid",
    ]
]
DENY = NEG | {
    "unable",
    "unavailable",
    "denied",
    "refused",
    "failed",
    "forbidden",
    "prohibited",
    "banned",
    "excluded",
    "except",
    "lacks",
    "lack",
    "lacking",
    "absent",
    "impossible",
    "cancelled",
    "canceled",
    "closed",
    "neither",
    "declined",
}
LIMIT = {
    "only",
    "exactly",
    "solely",
    "single",
    "exclusively",
    "unique",
    "total",
    "altogether",
    "just",
    "precisely",
}
QUAL = {
    "possibly",
    "maybe",
    "could",
    "reportedly",
    "allegedly",
    "may",
    "likely",
    "might",
    "planned",
    "plans",
    "scheduled",
    "hoped",
    "proposed",
    "whether",
    "if",
    "either",
    "or",
    "unless",
    "conditional",
    "unclear",
    "unknown",
    "undetermined",
    "pending",
    "unconfirmed",
    "uncertain",
}
STOP = (
    AUX
    | NEG
    | LIMIT
    | {
        "it",
        "in",
        "its",
        "this",
        "that",
        "these",
        "those",
        "on",
        "for",
        "at",
        "as",
        "from",
        "into",
        "and",
        "with",
        "but",
        "or",
        "an",
        "their",
        "his",
        "her",
        "they",
        "she",
        "he",
        "were",
        "also",
        "which",
        "who",
        "s",
    }
)


def slots(t):
    # Extract value types, not judgments. A different value can be about a different item.
    out = []
    for i, w in enumerate(t):
        if w in DAYS:
            k = "day"
        elif w in MONTHS:
            k = "month"
        elif w.isdecimal() or w in NUM:
            k = "num"
        elif w in {"first", "second", "third", "fourth", "last"}:
            k = "ordinal"
        else:
            continue
        value = str(NUM.index(w)) if w in NUM else w
        out.append((k, value, stem(t[i + 1]) if i + 1 < len(t) else ""))
    return out


def directional(u, v):
    """Role-order features use shared content tokens, preserving the sign of order."""
    order = [u.index(s) for s in dict.fromkeys(v) if s in u]
    pairs = list(itertools.combinations(order, 2))
    inv = sum(a > b for a, b in pairs)
    return [
        len(order) > 1,
        inv > 0,
        inv / max(len(pairs), 1),
        len(order) > 1 and order[0] > order[-1],
    ]


def anchors(p, h):
    a, b = words(p), words(h)
    x, y = set(a), set(b)
    u, v = ([stem(s) for s in t if s not in STOP] for t in (a, b))
    vals, targets = slots(a), slots(b)
    disjoint = any(k == l and w != r for k, w, _ in vals for l, r, _ in targets)
    same = any(k == l and w == r for k, w, _ in vals for l, r, _ in targets)
    bound = any(
        k == l and w != r and z and z == q for k, w, z in vals for l, r, q in targets
    )
    n, m = bool(x & DENY), bool(y & DENY)
    other = any(
        (i in x - y and j in y - x) or (j in x - y and i in y - x) for i, j in OPP
    )
    role = directional(u, v)
    rev = bool(role[3]) != (("by" in x) != ("by" in y)) if role[0] else False
    # A named entity, value or topic absent from the observation can indicate missing evidence.
    names = {
        s.casefold()
        for s in re.findall(r"\b[A-Z][\w-]*", h)
        if s.casefold() not in STOP
    }
    named = names - set(DAYS + MONTHS)
    coverage = len(set(v) & set(u)) / max(1, len(set(v)))
    shortfall = len(set(v) - set(u))
    denial = n != m
    clash = any((denial, other, disjoint and not same, rev))
    return [
        same,
        disjoint,
        disjoint and not same,
        bound,
        bool(targets and not vals),
        denial,
        n and m,
        n,
        other,
        rev,
        *role,
        bool(x & LIMIT),
        bool(x & QUAL),
        bool(y & QUAL),
        bool(x & QUAL) and not bool(y & QUAL),
        bool(named - x),
        len(named - x) / max(1, len(named)),
        coverage,
        shortfall,
        clash,
        coverage * clash,
        coverage * (not clash),
        coverage * denial,
        coverage * other,
        coverage * rev,
        coverage * (disjoint and not same),
        coverage * (bool(x & LIMIT) or denial),
        shortfall * (not clash),
    ]


def extract(p, h, bank, hybrid):
    f = pair_features(p, h, bank, hybrid)
    items = spans(p)
    z = unit(np.stack([bank[s] for s in [h, *items]]))
    sim = z[1:] @ z[0]
    i = int(np.argmax(sim))
    # Nearest-window evidence, residual of the claim outside the premise span
    # and under-determination by competing sentences.
    a = z[1:]
    residual = 1 - sim @ np.linalg.solve(a @ a.T + 0.01 * np.eye(len(a)), sim)
    g = [
        sim[i] - np.median(sim),
        residual,
        sim[i] * f[25],
        sim[i] * f[22],
        sim[i] * f[23],
    ]
    return np.array([*f, *anchors(p, h), *anchors(items[i], h), *g], float)


def fit(x, ridge=12.0, rank=1.0, new_weight=2.0, historical=156):
    """x is grouped [claim group, correct class, feature]. Training labels only."""
    n, k, d = x.shape
    if k != 3 or not np.isfinite(x).all():
        raise ValueError("invalid training data")
    weights = np.where(np.arange(n) < historical, 1.0, new_weight)
    weights /= weights.mean()
    w = {"center": x.mean((0, 1)), "spread": x.std((0, 1))}
    a = standard(x, w)
    eye = np.eye(k)
    pairs = list(itertools.combinations(range(k), 2))

    def obj(t):
        beta = t.reshape(d, k)
        s = a @ beta
        value = np.sum(
            (logsumexp(s, axis=2) - np.diagonal(s, axis1=1, axis2=2)) * weights[:, None]
        )
        err = (softmax(s, axis=2) - eye) * weights[:, None, None]
        for i, j in pairs:
            delta = (s[:, i, i] - s[:, i, j]) - (s[:, j, i] - s[:, j, j])
            value += rank * (weights @ np.logaddexp(0, -delta))
            g = -rank * weights * expit(-delta)
            err[:, i, i] += g
            err[:, i, j] -= g
            err[:, j, i] -= g
            err[:, j, j] += g
        grad = a.reshape(-1, d).T @ err.reshape(-1, k)
        return value + ridge * (t @ t) / 2, grad.ravel() + ridge * t

    from scipy.optimize import minimize

    opt = minimize(
        obj, np.zeros(d * k), jac=True, method="L-BFGS-B", options={"maxiter": 500}
    )
    if not opt.success:
        raise ValueError(opt.message)
    return {**w, "beta": opt.x.reshape(d, k)}


def score(x, w):
    return softmax(standard(x, w) @ w["beta"], axis=-1)


def classify(p, h, bank, hybrid, model):
    s = score(extract(p, h, bank, hybrid), model)
    return {
        "prediction": LABELS[int(s.argmax())],
        "scores": dict(zip(LABELS, s.tolist(), strict=True)),
        "verified": False,
    }
