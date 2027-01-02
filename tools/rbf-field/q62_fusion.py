"""Follow-up. Score competing verbs separately and keep the local polarity."""

from pathlib import Path

import numpy as np
from q54_decoder import unit
from q57_cache import stream
from q62_reference import references
from q62_selector import Reader, V, ridge

GAIN = 0.045


def presence(folder):
    vec, _ = stream(folder, "train")
    rows = references()
    x = unit(np.stack([vec[r["text"]] for r in rows]))
    y = np.tile(np.repeat([0.0, 1.0, 1.0], 4), len(rows) // 12)
    center = x.mean(0)
    return np.r_[ridge(x - center, y - y.mean(), 0.05), y.mean()]


class Fusion(Reader):
    def __init__(self, weights, file=None, gate=None):
        super().__init__(weights, "roles", file)
        self.gate = (
            np.load(Path(weights) / "q62-presence.npy", allow_pickle=False)
            if gate is None
            else gate
        )
        if self.gate.shape != (1025,) or not np.isfinite(self.gate).all():
            raise ValueError("invalid presence readout")

    def select(self, row, proposal, vectors):
        anchor = super().select(row, proposal, vectors)
        answer = dict(anchor, selector="q62b")
        if anchor["reason"] != "roles":
            return answer
        x = unit(row)[0]
        z = x - self.state["center"]
        strength = float(z @ self.gate[:-1] + self.gate[-1])
        answer["proposal_score"] = strength
        if strength < 0.5:
            return answer
        cos = unit(vectors) @ x
        y = z @ self.state["field"] + self.state["offset"]
        options = proposal["options"]
        same = [
            i
            for i, o in enumerate(options)
            if o["frame"]["actor"] == anchor["frame"]["actor"]
            and o["frame"]["negative"] == anchor["frame"]["negative"]
        ]

        def rank(i):
            verb = options[i]["frame"]["verb"]
            evidence = max(
                cos[j] for j, o in enumerate(options) if o["frame"]["verb"] == verb
            )
            return evidence + GAIN * y[V.index(verb)], cos[i], -i

        j = max(same, key=rank)
        return dict(
            answer,
            index=j,
            caption=options[j]["text"],
            frame=options[j]["frame"],
            cosine=float(cos[j]),
            reason="verb-fusion",
        )
