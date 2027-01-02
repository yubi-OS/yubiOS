"""One raw embedding in, at most nine proposed sentences out. No candidate bank."""

import itertools
from pathlib import Path

import numpy as np
from q54_decoder import decode, unit
from q54_feedback import Beam, choose
from q55_frames import FIELDS, VALUES, fact, render

NAMES = (*FIELDS, "voice")
ROUTES = ("event", "prose", "caption")


def evidence(x, w):
    z = unit(x)
    if len(z) != 1:
        raise ValueError("one observation required")
    prediction = (z[0] - w["mean"]) @ w["weights"] + w["offset"]
    if not np.isfinite(prediction).all():
        raise ValueError("invalid scores")
    return prediction


def make_frames(scores):
    """Profile two identities jointly. Explicitly keep both role orders."""
    blocks = np.split(scores, np.cumsum(list(map(len, VALUES)))[:-1])
    if any(len(a) != len(b) for a, b in zip(blocks, VALUES, strict=True)):
        raise ValueError("feature dimensions")
    left, right = blocks[:2]
    pool = np.argsort(-(left + right), kind="stable")[:4]

    def orientation(i, j):
        return float(left[i] + right[j])

    identities = []
    for i, j in itertools.combinations(pool, 2):
        if orientation(j, i) > orientation(i, j):
            i, j = j, i
        # Both entities must be present. Do not pay twice for the preferred direction.
        strength = left[i] + right[i] + left[j] + right[j]
        identities.append((i, j, strength))
    other = [np.argsort(-a, kind="stable")[:2] for a in blocks[2:]]
    combos = []
    for i, j, s in identities:
        for choice in itertools.product(*other):
            total = s + sum(b[k] for k, b in zip(choice, blocks[2:], strict=True))
            combos.append((float(total), i, j, choice))
    result = []
    for _, i, j, choice in sorted(combos, key=lambda t: -t[0])[:5]:
        for indices in ((i, j, *choice), (j, i, *choice)):
            f = {k: v[ix] for k, v, ix in zip(NAMES, VALUES, indices, strict=True)}
            result.append({"text": render(f), "frame": fact(f)})
    return result[:9]


class Generator:
    def __init__(self, directory):
        self.root = Path(directory)
        with np.load(self.root / "event.npz", allow_pickle=False) as f:
            self.event = {k: f["event_" + k] for k in ("mean", "weights", "offset")}
            self.router = {k: f["route_" + k] for k in ("mean", "weights", "offset")}
        self.beams = {}

    def propose(self, row):
        scores = evidence(row, self.router)
        route = ROUTES[int(scores.argmax())]
        if route == "event":
            options = make_frames(evidence(row, self.event))
        else:
            path = self.root / ("decoder.npz" if route == "caption" else "language.npz")
            if route not in self.beams:
                self.beams[route] = Beam(path)
            texts = list(dict.fromkeys([*decode(path, row), *self.beams[route](row)]))
            options = [{"text": t, "frame": None} for t in texts]
        return {"route": route, "routing_scores": scores.tolist(), "options": options}


def select(row, proposal, vectors):
    """Q54 cosine tie-breaking and selection unchanged. Scores are not probabilities."""
    strings = [o["text"] for o in proposal["options"]]
    best = choose(row, strings, vectors)
    return {
        **best,
        "frame": proposal["options"][best["index"]]["frame"],
        "route": proposal["route"],
    }
