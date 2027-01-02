"""Rank Q55b surfaces without changing candidate membership or feedback requests."""

from pathlib import Path

import numpy as np
from q54_decoder import unit
from q55_frames import PEOPLE
from q55_generate import select
from q55b_generate import parse

WEIGHT = 0.05
ANCHOR = 0.9995


class Selector:
    """A shared signed role readout with a fitted voice interaction."""

    def __init__(self, directory):
        with np.load(Path(directory) / "direction.npz", allow_pickle=False) as arrays:
            self.mean = arrays["mean"]
            self.voice = arrays["voice"]
            self.offset = arrays["offset"]
            self.axes = arrays["axes"]
            if tuple(arrays["people"].tolist()) != PEOPLE:
                raise ValueError("different person inventory")
        for z, shape in [
            (self.mean, (1024,)),
            (self.voice, (1024,)),
            (self.offset, ()),
            (self.axes, (2, 1024, len(PEOPLE))),
        ]:
            if z.shape != shape or not np.isfinite(z).all():
                raise ValueError("invalid direction checkpoint")

    def evidence(self, row):
        x = unit(row)
        if len(x) != 1:
            raise ValueError("one observation required")
        centered = x[0] - self.mean
        voice = float(centered @ self.voice + self.offset)
        base = centered @ self.axes[0]
        interaction = voice * (centered @ self.axes[1])
        return voice, base, interaction

    def select(self, row, proposal, vectors, *, mode="q56"):
        if mode not in ("q56", "no_voice", "unsigned", "inverted", "unprotected"):
            raise ValueError("unknown scoring rule")
        base = select(row, proposal, vectors)
        answer = {**base, "selector": mode, "cosine_index": base["index"]}
        if base["route"] != "event":
            return {**answer, "reason": "non-event"}
        items = proposal["options"]
        frames = [parse(o["text"]) for o in items]
        if any(
            f is None or f != o["frame"] for f, o in zip(frames, items, strict=True)
        ):
            raise ValueError("invalid generated event")
        if base["cosine"] >= ANCHOR and mode != "unprotected":
            return {**answer, "reason": "near-match"}
        voice, main, inter = self.evidence(row)
        roles = main if mode == "no_voice" else main + inter
        margins = np.array(
            [
                roles[PEOPLE.index(f["actor"])] - roles[PEOPLE.index(f["recipient"])]
                for f in frames
            ]
        )
        if mode == "unsigned":
            margins = np.abs(margins)
        if mode == "inverted":
            margins = -margins
        cos = unit(vectors) @ unit(row)[0]
        rank = cos + (WEIGHT / 2) * margins
        if not np.isfinite(rank).all():
            raise ValueError("invalid ranking")
        i = int(np.argmax(rank))
        return {
            **answer,
            "reason": "direction",
            "index": i,
            "caption": items[i]["text"],
            "frame": frames[i],
            "cosine": float(cos[i]),
            "role_margin": float(margins[i]),
            "voice_score": voice,
            "ranking_score": float(rank[i]),
        }
