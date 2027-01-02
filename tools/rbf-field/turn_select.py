"""Optional role selector for SSM. Inputs are one vector and its generated options."""

import re

import numpy as np
from q54_decoder import unit
from q55_frames import PEOPLE
from q55b_generate import parse
from q56_select import ANCHOR, WEIGHT, Selector

SURFACES = (0, 1, 2, 3, 4, 8)
EPS = 1e-12


def mirrors(proposal):
    """Keep exact wording, reverse only the two controlled participant tokens."""
    opts = proposal["options"]
    if len(opts) != 9:
        raise ValueError("expected Q55b event options")
    f = opts[0]["frame"]
    a, b = f["actor"], f["recipient"]
    swap = {a: b, b: a}
    other = dict(f, actor=b, recipient=a)
    if a == b or a not in PEOPLE or b not in PEOPLE:
        raise ValueError("invalid participants")
    strings = []
    for i, opt in enumerate(opts):
        g = parse(opt["text"])
        if not g or g != opt["frame"]:
            raise ValueError("invalid event")
        if i in SURFACES:
            if g != f:
                raise ValueError("expected six matched frames")
            s = re.sub(r"\b[A-Za-z]+\b", lambda m: swap.get(m[0], m[0]), opt["text"])
            if parse(s) != other:
                raise ValueError("invalid swapped event")
            strings.append(s)
        elif (g["actor"], g["recipient"]) != ((b, a) if i == 5 else (a, b)):
            raise ValueError("unexpected candidate direction")
    if strings[0] != opts[5]["text"] or len(set(strings)) != 6:
        raise ValueError("reverse key or duplicate wording")
    return strings


def tangent(x, center):
    length = float(center @ center)
    if length <= EPS:
        return None
    return x - center * ((x @ center) / length)


def coordinates(model, row, proposal, vectors, reverse):
    """Return the local geometry, two signed contributions and voice estimate."""
    x = unit(row)[0]
    keys = unit(vectors)
    pairs = np.stack((keys[list(SURFACES)], unit(reverse)))
    if pairs.shape != (2, 6, 1024) or not np.array_equal(pairs[1, 0], keys[5]):
        raise ValueError("missing or inconsistent mirror vectors")
    f = proposal["options"][0]["frame"]
    a, b = (PEOPLE.index(f[k]) for k in ("actor", "recipient"))
    voice = model.evidence(row)[0]
    axes = model.axes[:, :, a] - model.axes[:, :, b]
    center = pairs.mean((0, 1))
    residual = tangent(x, center)
    if residual is None:
        return None
    parts = np.array([WEIGHT, WEIGHT * voice]) * (axes @ residual)
    return center, residual, parts, voice


class Projected(Selector):
    """Use the even local axis to remove shared displacement from the signed head."""

    needs_mirrors = True

    def select(self, row, proposal, vectors, *, embeddings):
        base = super().select(row, proposal, vectors)

        def fallback(reason):
            return {
                **base,
                "selector": "projected",
                "reason": reason,
                "fallback": "q56",
            }

        if proposal["route"] != "event":
            return fallback("non-event")
        if base["reason"] == "near-match":
            return fallback("near-match")
        swaps = mirrors(proposal)
        bank = embeddings.get(swaps[1:])
        reverse = np.stack([vectors[5], *(bank[s] for s in swaps[1:])])
        data = coordinates(self, row, proposal, vectors, reverse)
        if data is None:
            return fallback("degenerate center")
        center, residual, parts, voice = data
        cos = unit(vectors) @ unit(row)[0]
        if cos.max() >= ANCHOR:
            raise ArithmeticError("anchor disagreement")
        scores = cos + np.where(np.arange(9) == 5, -0.5, 0.5) * parts.sum()
        margin = float(np.max(np.delete(scores, 5)) - scores[5])
        if not np.isfinite(scores).all():
            raise ValueError("nonfinite projected score")
        if abs(margin) <= EPS:
            return fallback("direction tie")
        i = int(np.argmax(scores))
        chosen = proposal["options"][i]
        return {
            "selector": "projected",
            "reason": "direction",
            "verified": False,
            "route": proposal["route"],
            "index": i,
            "caption": chosen["text"],
            "frame": chosen["frame"],
            "cosine": float(cos[i]),
            "cosine_index": int(cos.argmax()),
            "candidates": len(scores),
            "ranking_score": float(scores[i]),
            "direction_gap": margin,
            "voice_score": voice,
            "role_terms": parts.tolist(),
            "center_norm": float(np.linalg.norm(center)),
            "residual_norm": float(np.linalg.norm(residual)),
        }
