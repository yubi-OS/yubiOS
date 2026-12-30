"""Q65e one-vector selector. Separate sender choice from the number of offers."""

import numpy as np
from q53_data import load, sha
from q54_decoder import unit
from q56_select import WEIGHT
from q65_reader import FIELD_GAIN, VERBS
from q65c_reader import Reader as Selective
from q65c_reader import _margins, predicates
from q65d_reader import Reader as Historical
from q65e_fit import ROOT

SHAPES = {
    "center": (1024,),
    "gate": (1024, 6),
    "prior": (6,),
    "shared": (1024, 16),
    "experts": (6, 1024, 16),
    "mu": (1024,),
    "bias": (7,),
    "target": (1024, 7),
}


def parameters(path):
    if sha(path) != load(ROOT / "training.json")["model"]:
        raise ValueError("construction model mismatch")
    with np.load(path, allow_pickle=False) as file:
        state = dict(file)
    if state.keys() != SHAPES.keys() or any(
        v.shape != SHAPES[k] or not np.isfinite(v).all() for k, v in state.items()
    ):
        raise ValueError("invalid construction model")
    return state


def fields(model, x):
    z = x - model["center"]
    gate = z @ model["gate"] + model["prior"]
    shared = z @ model["shared"]
    local = gate @ (z @ model["experts"])
    target = (x - model["mu"]) @ model["target"] + model["bias"]
    return shared, local, target


def choose(logits, same, reference, shared, local, low, *, mode="full"):
    """Each difference is in favor of the sender of the first candidate."""
    if not (same.any() and (~same).any()):
        raise ValueError("missing opposite sender")
    gap = (reference[same].max() - reference[~same].max()) / (WEIGHT / 2)
    if mode not in ("full", "shared", "reference", "no_reference"):
        raise ValueError("unknown ablation")
    score = (shared if mode != "reference" else 0) + (
        1.5 * local if mode in ("full", "no_reference") else 0
    )
    if mode != "no_reference":
        score += (4 if low else 0.5) * gap
    if not np.isfinite(score) or not np.isfinite(logits).all():
        raise ValueError("nonfinite Q65e score")
    positive = score > 0 if score else same[reference.argmax()]
    return int(np.argmax(np.where(same == positive, logits, -np.inf))), float(score)


class Reader(Historical):
    def __init__(self, weights, file=None, *, model=None):
        super().__init__(weights, file)
        self.construction = parameters(
            ROOT / "construction.npz" if model is None else model
        )

    def select(self, row, proposal, vectors):
        return self.evaluate(row, proposal, vectors)

    def evaluate(self, row, proposal, vectors, *, mode="full", old_target=False):
        # Reuse previous validation, Q56 bypass, and single-observation competition test.
        first = Selective.select(self, row, proposal, vectors)
        if first["reason"] != "field-fusion":
            return dict(first, selector="q65e")
        x = unit(row)[0]
        options = proposal["options"]
        frames = [o["frame"] for o in options]
        a, b = frames[0]["actor"], frames[0]["recipient"]
        if any({f["actor"], f["recipient"]} != {a, b} for f in frames):
            raise ValueError("mixed participant pairs")
        same = np.array([f["actor"] == a for f in frames])
        low = first["low_competition"]
        cos = unit(vectors) @ x
        prior, old = self._read(x)
        reference = cos + WEIGHT / 2 * _margins(prior, frames)
        z = x - self.center
        v = predicates(old, z @ self.specialist, low, len(frames))
        d = old[32:38] + (z @ self.pair["delta"] + self.pair["bias"])[:6]
        v = v + (0.25 if low else 0.5) * (d - v)
        sign = first["sign_margin"]
        global_roles, local, target = fields(self.construction, x)
        if not old_target:
            v = 0.5 * (v + target[:6])
            sign = 0.75 * sign + 0.25 * target[6]
        logits = (
            cos
            + FIELD_GAIN[1] * np.array([v[VERBS.index(f["verb"])] for f in frames])
            + FIELD_GAIN[2]
            * sign
            * np.array([1 if f["negative"] else -1 for f in frames])
        )
        j, score = choose(
            logits,
            same,
            reference,
            _margins(global_roles, frames[:1])[0],
            _margins(local, frames[:1])[0],
            low,
            mode=mode,
        )
        return dict(
            first,
            selector="q65e",
            index=j,
            frame=frames[j],
            caption=options[j]["text"],
            role_margin=score if same[j] else -score,
            sign_margin=float(sign),
            ranking_score=float(logits[j]),
            cosine=float(cos[j]),
            reverse_bonus=0.0,
            role_correction=0.0,
            verified=False,
        )
