"""Q59 opt-in order-aware reader. Scores are unverified, even on exact matches."""

from pathlib import Path

import numpy as np
from q54_decoder import unit
from q56_select import Selector
from turn_relative import keys
from turn_select import EPS, SURFACES, coordinates, mirrors


def ridge(x, y, penalty=0.1):
    """No intercept. Return coefficients in the original signed units."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if (
        x.ndim != 2
        or len(x) == 0
        or y.shape != (len(x),)
        or not np.isfinite(x).all()
        or not np.isfinite(y).all()
        or not np.isfinite(penalty)
        or penalty <= 0
    ):
        raise ValueError("invalid reference")
    rms = np.sqrt(np.mean(x * x, 0))
    if np.any(rms <= EPS):
        raise ValueError("constant zero feature")
    z = x / rms
    return (
        np.linalg.solve(z.T @ z + penalty * len(x) * np.eye(z.shape[1]), z.T @ y) / rms
    )


def gate(x, axis, offset):
    # A clipped interpolation weight. It has not been calibrated as a probability.
    return np.clip((1 + x @ axis + offset) / 2, 0, 1)


def interpolate(scores, p):
    return scores[..., 0] * p + scores[..., 1] * (1 - p)


def features(model, row, proposal, vectors, embeddings):
    """Six swapped wordings, two relative clauses and the projected role terms."""
    pairs = mirrors(proposal)
    aux = keys(proposal["options"][0]["frame"])
    bank = embeddings.get(pairs[1:] + aux)
    reverse = np.stack([vectors[5], *(bank[s] for s in pairs[1:])])
    result = coordinates(model, row, proposal, vectors, reverse)
    if result is None:
        return None
    x = unit(row)[0]
    delta = (unit(vectors)[list(SURFACES)] - unit(reverse)) @ x
    a, b = unit(np.stack([bank[t] for t in aux])) @ x
    return np.r_[delta, a - b, result[2]]


class Focus(Selector):
    """Learn the likely argument order, then mix two signed experts."""

    needs_mirrors = True

    def __init__(self, weights, mode="focus"):
        super().__init__(weights)
        if mode not in ("focus", "linear59"):
            raise ValueError("unknown order model")
        self.mode = mode
        shapes = {
            "axis": (1024,),
            "offset": (),
            "experts": (9, 2),
            "linear": (9,),
            "pooled": (9,),
        }
        with np.load(Path(weights) / "q59-focus.npz", allow_pickle=False) as f:
            if set(f.files) != set(shapes):
                raise ValueError("incomplete Q59 model")
            self.fit = {k: f[k] for k in shapes}
        for k, shape in shapes.items():
            if self.fit[k].shape != shape or not np.isfinite(self.fit[k]).all():
                raise ValueError("bad Q59 coefficient " + k)

    def select(self, row, proposal, vectors, *, embeddings):
        base = super().select(row, proposal, vectors)
        fallback = {**base, "selector": self.mode, "fallback": "q56"}
        if base["reason"] != "direction":
            return fallback
        s = features(self, row, proposal, vectors, embeddings)
        if s is None:
            return {**fallback, "reason": "degenerate center"}
        x = unit(row)[0]
        w = self.fit
        p = float(gate(x, w["axis"], w["offset"]))
        margin = float(
            interpolate(s @ w["experts"], p)
            if self.mode == "focus"
            else s @ w["linear"]
        )
        if abs(margin) <= EPS:
            return {**fallback, "reason": "direction tie"}
        cosine = unit(vectors) @ x
        i = (
            5
            if margin < 0
            else int(np.argmax(np.where(np.arange(9) == 5, -np.inf, cosine)))
        )
        chosen = proposal["options"][i]
        return {
            "selector": self.mode,
            "route": "event",
            "reason": "direction",
            "index": i,
            "caption": chosen["text"],
            "frame": chosen["frame"],
            "verified": False,
            "candidates": len(vectors),
            "cosine": float(cosine[i]),
            "direction_gap": margin,
            "actor_first_weight": p,
        }
