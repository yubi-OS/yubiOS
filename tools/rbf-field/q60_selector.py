"""Q60 opt-in selector. The caller supplies the frozen Q55b menu and embeddings."""

import sys
from pathlib import Path

import numpy as np
from q53_data import save, sha
from q54_decoder import unit
from q56_select import ANCHOR, Selector
from q60_head import _fit, _training, fit, predict, validate


def train(folders, weights, folder):
    """Freeze the full development fit and the seed of the control permutation."""
    state = fit(folders, weights)
    validate(state)
    file = folder / "q60.npz"
    np.savez_compressed(file, **state)
    lock = {
        "model": sha(file),
        "head": sha(Path(__file__).with_name("q60_head.py")),
        "q56": sha(weights / "direction.npz"),
        "training": [sha(f / "panel.json") for f in folders],
        "shuffle_seed": 606002,
    }
    save(folder / "model.json", lock)
    return lock


def shuffled(folders, baseline, seed):
    rows, x = _training(folders)
    perm = np.random.default_rng(seed).permutation(len(rows))
    return _fit([rows[i] for i in perm], x, baseline)


class Joint(Selector):
    def __init__(self, directory):
        super().__init__(directory)
        with np.load(Path(directory) / "q60.npz", allow_pickle=False) as f:
            self.state = dict(f)
        validate(self.state)
        for k in ("mean", "axes", "voice", "offset"):
            if not np.array_equal(self.state[k], getattr(self, k)):
                raise ValueError("Q60 requires matching Q56 parameters")

    def select(self, row, proposal, vectors):
        j = predict(self.state, row, proposal, vectors)
        item = proposal["options"][j]
        cos = unit(vectors) @ unit(row)[0]
        reason = "joint" if proposal["route"] == "event" else "non-event"
        if reason == "joint" and cos.max() >= ANCHOR:
            reason = "near-match"
        return {
            "selector": "joint60",
            "index": j,
            "verified": False,
            "route": proposal["route"],
            "reason": reason,
            "caption": item["text"],
            "frame": item["frame"],
            "cosine": float(cos[j]),
            "candidates": len(cos),
        }


if __name__ == "__main__":
    *refs, weights, folder = map(Path, sys.argv[1:])
    print(train(tuple(refs), weights, folder))
