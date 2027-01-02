"""Research-only constraints over Q56 proposals. Inputs contain no truth or pairing labels."""

import itertools

import numpy as np
from q54_decoder import unit
from q55_frames import PEOPLE
from q55_generate import select
from q56_select import ANCHOR, WEIGHT


def key(frame):
    return frame["actor"], frame["recipient"]


def choose_one(model, row, group, vectors):
    """Both directions compete within this observation. No cross-observation state."""
    baseline = select(row, group, vectors)
    signed = model.select(row, group, vectors)
    picks = {
        "first": 0,
        "cosine": baseline["index"],
        "q56": signed["index"],
        "no_voice": model.select(row, group, vectors, mode="no_voice")["index"],
    }
    cos = unit(vectors) @ unit(row)[0]
    if group["route"] != "event":
        return {
            **picks,
            "hard": picks["q56"],
            "agree": False,
            "gap": None,
            "cos": cos.tolist(),
            "score": cos.tolist(),
        }
    _, main, inter = model.evidence(row)
    roles = main + inter
    directions = [key(opt["frame"]) for opt in group["options"]]
    a, b = directions[0]
    if a == b or set(directions) != {(a, b), (b, a)}:
        raise ValueError("need one event with both orientations")
    d = roles[PEOPLE.index(a)] - roles[PEOPLE.index(b)]
    margins = np.array([d if pair == (a, b) else -d for pair in directions])
    anchored = baseline["cosine"] >= ANCHOR
    scores = cos if anchored else cos + WEIGHT * 0.5 * margins
    if int(np.argmax(scores)) != picks["q56"]:
        raise ValueError("frozen selection changed")
    # Break a zero role margin using the original cosine ordering.
    hard = int(np.argmax(np.where(margins >= 0, cos, -np.inf)))
    best = picks["q56"]
    opposing = max(
        s
        for s, pair in zip(scores, directions, strict=True)
        if pair != directions[best]
    )
    return {
        **picks,
        "hard": picks["cosine"] if anchored else hard,
        "agree": bool(margins[picks["cosine"]] > 0),
        "gap": float(scores[best] - opposing),
        "cos": cos.tolist(),
        "score": scores.tolist(),
    }


def joint(left, right, rule):
    """Secondary experiment only. A caller has to supply the pair and relationship."""
    if rule not in ("same", "opposite"):
        raise ValueError(rule)

    def options(pair):
        proposal, decision = pair
        if proposal["route"] != "event":
            return []
        return [
            (key(o["frame"]), s)
            for o, s in zip(proposal["options"], decision["score"], strict=True)
        ]

    eligible = []
    for (i, (a, x)), (j, (b, y)) in itertools.product(
        enumerate(options(left)), enumerate(options(right))
    ):
        if a == (b if rule == "same" else b[::-1]):
            eligible.append((x + y, i, j))
    if not eligible:
        return None
    # Stable list order resolves ties within a direction. A tie between directions
    # supplies no evidence for choosing which endpoint has which role.
    value = max(v for v, _, _ in eligible)
    best = [(i, j) for v, i, j in eligible if v == value]
    if len({key(left[0]["options"][i]["frame"]) for i, _ in best}) != 1:
        return None
    return best[0]
