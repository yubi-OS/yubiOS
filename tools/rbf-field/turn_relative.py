"""Two auxiliary contrasts. No source text, targets or grammar labels are used."""

import numpy as np
from q54_decoder import unit
from q55_frames import PAST
from turn_select import EPS, Projected, mirrors


def keys(f):
    a, b = f["actor"], f["recipient"]
    v = "did not " + f["verb"] if f["negative"] else PAST[f["verb"]]
    obj = f"{f['count']} {f['item']}"
    return [f"{r} was the one to whom {s} {v} {obj}." for s, r in ((a, b), (b, a))]


class Relative(Projected):
    """Keep projection unless the relative construction wins a matched search."""

    def select(self, row, proposal, vectors, *, embeddings):
        default = super().select(row, proposal, vectors, embeddings=embeddings)
        keep = {**default, "selector": "relative", "relative_used": False}
        if "fallback" in default:
            return keep
        opts = proposal["options"]
        anchor = keys(opts[0]["frame"])
        extra = mirrors(proposal)[1:]
        bank = embeddings.get(extra + anchor)
        x = unit(row)[0]
        cos = unit(vectors) @ x
        other = unit(np.stack([bank[t] for t in extra + anchor])) @ x
        a, b = other[-2:]
        if max(a, b) <= max(cos.max(), other[:-2].max()) + EPS or abs(a - b) <= EPS:
            return keep
        # Role information alone comes from the new contrast. Pick the best
        # eligible string on that side from the frozen nine original captions.
        i = int(np.where(np.arange(9) != 5, cos, -np.inf).argmax()) if a > b else 5
        return {
            "selector": "relative",
            "relative_used": True,
            "reason": "relative contrast",
            "verified": False,
            "route": "event",
            "index": i,
            "caption": opts[i]["text"],
            "frame": opts[i]["frame"],
            "candidates": len(opts),
            "cosine": float(cos[i]),
            "cosine_index": int(cos.argmax()),
            "direction_gap": float(a - b),
        }
