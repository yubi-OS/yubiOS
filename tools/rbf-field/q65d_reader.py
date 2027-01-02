"""Q65d. Protect the matched Q56 direction unless all role contrasts dissent."""

from pathlib import Path

import numpy as np
from q53_data import load, sha
from q54_decoder import unit
from q65_reader import FIELD_GAIN, VERBS
from q65c_reader import Reader as Selective
from q65c_reader import _margins, predicates, role_field
from q65d_fit import ROOT

SHAPES = {"roles": (2, 1024, 16), "delta": (1024, 7), "bias": (7,)}


def parameters(file):
    if sha(file) != load(ROOT / "training.json")["model"]:
        raise ValueError("Q65d checkpoint mismatch")
    with np.load(file, allow_pickle=False) as fp:
        state = dict(fp)
    if state.keys() != SHAPES.keys() or any(
        state[k].shape != shape or not np.isfinite(state[k]).all()
        for k, shape in SHAPES.items()
    ):
        raise ValueError("invalid Q65d checkpoint")
    return state


def constrained(scores, actors, stock, margins, low):
    """A tie on any axis retains the reference sender under competition."""
    if not np.isfinite(scores).all() or not np.isfinite(margins).all():
        raise ValueError("invalid Q65d score")
    locked = not low and not all(v < 0 for v in margins)
    eligible = np.array([not locked or a == actors[stock] for a in actors])
    return int(np.argmax(np.where(eligible, scores, -np.inf))), locked


class Reader(Selective):
    def __init__(self, weights, file=None, *, pair=None):
        super().__init__(weights, file)
        self.pair = parameters(Path(pair) if pair is not None else ROOT / "pair.npz")

    def select(self, row, proposal, vectors):
        old = super().select(row, proposal, vectors)
        if old["reason"] != "field-fusion":
            return dict(old, selector="q65d")
        opts = proposal["options"]
        frames = [o["frame"] for o in opts]
        low = old["low_competition"]
        stock = old["stock_index"]
        x, keys = unit(row)[0], unit(vectors)
        z = x - self.center
        prior, fields = self._read(x)
        mid = np.mean([role_field(*self._read(keys[i]), low) for i in (0, 5)], axis=0)
        correction = mid * (0.5 if low else 0.25)
        roles = role_field(prior, fields, low) - correction
        margins = _margins(roles, frames)
        residual = z @ self.pair["delta"] + self.pair["bias"]
        order = float(np.clip(fields[39] + residual[6], -1, 1))
        signed = [float(margins[stock])]
        for axis, scale in zip(self.pair["roles"], (1, order), strict=True):
            signed.append(float(_margins(scale * (z @ axis), [frames[stock]])[0]))
        target = fields[32:38] + residual[:6]
        previous = predicates(fields, z @ self.specialist, low, len(frames))
        fraction = 0.25 if low else 0.5
        verbs = (1 - fraction) * previous + fraction * target
        cos = keys @ x
        scores = (
            cos
            + FIELD_GAIN[0] * margins
            + FIELD_GAIN[1] * np.array([verbs[VERBS.index(f["verb"])] for f in frames])
            + FIELD_GAIN[2]
            * old["sign_margin"]
            * np.array([1 if f["negative"] else -1 for f in frames])
        )
        j, locked = constrained(
            scores, [f["actor"] for f in frames], stock, signed, low
        )
        return dict(
            old,
            selector="q65d",
            index=j,
            frame=frames[j],
            caption=opts[j]["text"],
            cosine=float(cos[j]),
            ranking_score=float(scores[j]),
            role_margin=float(margins[j]),
            order_margin=order,
            role_correction=float(_margins(correction, [frames[j]])[0]),
            reverse_bonus=0.0,
            sender_locked=locked,
            stock_margins=signed,
            verb_fraction=fraction,
            verified=False,
        )
