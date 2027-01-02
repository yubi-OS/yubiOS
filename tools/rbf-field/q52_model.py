"""Frozen SSM reader. No text, status, purchase ranks or paired queries at inference."""

from pathlib import Path

import numpy as np
from q51_model import EPS, features, margin, schedule, slots
from q51b_model import factors
from scipy.special import expit

D = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q52"


def unit(z):
    z = np.asarray(z, dtype=float)
    n = np.linalg.norm(z, axis=-1, keepdims=True)
    if not np.isfinite(n).all() or np.any(n <= EPS):
        raise ValueError("invalid embedding")
    return z / n


def bank_inputs(x, k):
    if (
        k.ndim != 3
        or k.shape[1] != 20
        or not len(k)
        or x.ndim != 2
        or x.shape[-1] != k.shape[-1]
    ):
        raise ValueError("expected paired key bank")
    # Four neutral keys and two complete factorial constructions for each event.
    p = (x @ k.reshape(-1, k.shape[-1]).T).reshape(len(x), len(k), 20)
    score = p[:, :, :4].max(-1)
    e = score.argmax(1)
    valid = (score >= score.max(1, keepdims=True) - EPS).sum(1) == 1
    sim = p[np.arange(len(x)), e]
    nearest = sim[:, 4:].reshape(len(x), 2, 2, 4).max((1, 3))
    m = nearest[:, 0] - nearest[:, 1]
    h = k[:, 4:12].reshape(len(k), 2, 2, 2, -1)
    centers = (h[:, 0] + h[:, 1, :, ::-1]).mean(1) * 0.5
    order = np.einsum("ij,ij->i", x, (centers[:, 0] - centers[:, 1])[e])
    # Average across the full reference factorial, invariant to slot exchange.
    residual = x - centers.mean(1)[e]
    return {"event": e, "valid": valid, "base": m, "order": order, "residual": residual}


def scores(f, w):
    voice, subject, grammar, assertion = (f["residual"] @ w["coef"] + w["intercept"]).T
    new = np.sign(f["order"]) * np.sign(voice) * subject
    nearest = f["base"]
    aligned = nearest * np.sign(new)
    # Features and trust test do not depend on which role slot was first.
    a = np.column_stack(
        [abs(subject), abs(voice), abs(f["order"]), aligned, abs(nearest), grammar]
    )
    return new, a, assertion


def route(f, w):
    new, a, assertion = scores(f, w)
    logit = ((a - w["center"]) / w["spread"]) @ w["cal"] + w["bias"]
    chance = expit(logit)
    trust = (a[:, 5] >= 0.45) & (abs(new) > EPS) & (a[:, 1] > 0.12) & (a[:, 2] > EPS)
    use = trust & (chance >= 0.55) & (f["base"] * new < 0)
    decision = np.where(use, new, f["base"])
    # Calibrator predicts the candidate sign. A disagreement reverses the bet.
    q = np.where(decision * new > 0, chance, 1 - chance)
    confidence = np.where(trust, q, expit(np.minimum(abs(f["base"]) * 350, 2)))
    confidence = np.where(f["valid"] & (abs(decision) > EPS), confidence, 0)
    # Soft downweight likely nonassertions. No source status is used.
    value = confidence * expit(4 * assertion)
    return decision, confidence, value, use, a[:, 5], chance


def receive(x, bank, w):
    g = features(x, bank, w["means"], True)
    t = margin(g, {"shrink": w["shrink"], "sentence": w["sentence"]}, "shrink")
    return slots(g, g["base"]), slots(g, t)


def compare(x, bank, w):
    f = bank_inputs(x, bank)
    selected, conf, value, use, grammar, chance = route(f, w)
    historical, _ = factors(x, bank, f["event"], w["q51b"])
    new, _, _ = scores(f, w)
    m = {
        "nearest": f["base"],
        "direct": historical["direct"],
        "q51b": historical["factor"],
        "residual": new,
        "selector": selected,
    }
    return {a: slots(f, s) for a, s in m.items()}, m, conf, value, use, grammar, chance


class Reader:
    def __init__(self, weights_path):
        with np.load(weights_path, allow_pickle=False) as a:
            self.w = {k: a[k] for k in a.files}
        if self.w["coef"].shape != (1024, 4) or not all(
            np.isfinite(v).all() for v in self.w.values()
        ):
            raise ValueError("invalid reader weights")

    def _inputs(self, x, bank):
        x, k = unit(x), unit(bank)
        if x.shape != (1024,) or k.ndim != 3 or not len(k) or k.shape[1:] != (20, 1024):
            raise ValueError("invalid query or bank dimensions")
        return x[None], k

    def propose(self, x, bank):
        u, k = self._inputs(x, bank)
        f = bank_inputs(u, k)
        m, c, _, used, *_ = route(f, self.w)
        slot = int(slots(f, m)[0])
        return {
            "slot": slot,
            "reader": "abstain" if slot < 0 else "residual" if used[0] else "nearest",
            "confidence": float(c[0]),
            "margin": float(m[0]),
        }

    def acquire(self, vectors, bank, budget, fallback=None):
        """Buy at most budget checks. fallback gives priority ranks, smallest first."""
        x, k = unit(vectors), unit(bank)
        if (
            x.ndim != 2
            or len(x) == 0
            or x.shape[1] != 1024
            or type(budget) is not int
            or not 0 <= budget <= len(x)
        ):
            raise ValueError("invalid query collection or budget")
        f = bank_inputs(x, k)
        m, c, value, sw, *_ = route(f, self.w)
        s = slots(f, m)
        old = np.arange(len(x)) if fallback is None else np.asarray(fallback)
        if (
            old.shape != (len(x),)
            or old.dtype.kind not in "fiu"
            or not np.isfinite(old).all()
            or len(np.unique(old)) != len(x)
        ):
            raise ValueError("expected one distinct priority rank per row")
        rank = np.argsort(np.argsort(-value, kind="stable")) if sw.any() else old
        return {
            "checks": schedule(rank, s, range(len(x)), budget),
            "slots": s.tolist(),
            "switched": sw.tolist(),
            "confidence": c.tolist(),
        }

    def readback(self, x, bank):
        u, k = self._inputs(x, bank)
        return int(receive(u, k, self.w)[1][0])
