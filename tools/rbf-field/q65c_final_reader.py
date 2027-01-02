"""Q65c clean predicate calibration. Keep the original menu and scope rules."""

from pathlib import Path

import numpy as np
from q53_data import load, sha
from q54_decoder import unit
from q65_reader import FIELD_GAIN, VERBS
from q65c_reader import Reader as Registered
from q65c_reader import _margins, predicates, role_field

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q65c/final"


def parameters(path, expected):
    if sha(path) != expected:
        raise ValueError("Q65c verb correction checksum mismatch")
    with np.load(path, allow_pickle=False) as fp:
        if sorted(fp.files) != ["axes", "intercept"]:
            raise ValueError("Q65c correction fields")
        axes, bias = fp["axes"], fp["intercept"]
        if (
            axes.shape != (1024, 6)
            or bias.shape != (6,)
            or not all(
                a.dtype == np.float64 and np.isfinite(a).all() for a in (axes, bias)
            )
        ):
            raise ValueError("invalid Q65c verb correction")
        return axes, bias


class Reader(Registered):
    def __init__(self, weights, file=None):
        super().__init__(weights, file)
        self.delta, self.constant = parameters(
            ROOT / "verbs.npz", load(ROOT / "fit.json")["correction"]
        )

    def select(self, row, proposal, vectors):
        old = super().select(row, proposal, vectors)
        result = dict(old, selector="q65c-calibrated")
        if old["reason"] != "field-fusion" or not old["low_competition"]:
            return result
        # Only replace the specialist contribution. In particular, there is no
        # competitive reversal bonus in the low-competition branch.
        x, keys = unit(row)[0], unit(vectors)
        frames = [o["frame"] for o in proposal["options"]]
        prior, fields = self._read(x)
        midpoint = np.mean(
            [role_field(*self._read(keys[i]), True) for i in (0, 5)], axis=0
        )
        margins = _margins(role_field(prior, fields, True) - 0.5 * midpoint, frames)
        z = x - self.center
        supplement = z @ self.delta + self.constant
        verbs = predicates(fields, z @ self.specialist + supplement, True, len(frames))
        cos = keys @ x
        scores = (
            cos
            + FIELD_GAIN[1] * np.array([verbs[VERBS.index(f["verb"])] for f in frames])
            + FIELD_GAIN[2]
            * old["sign_margin"]
            * np.array([1 if f["negative"] else -1 for f in frames])
            + FIELD_GAIN[0] * margins
        )
        if not np.isfinite(scores).all():
            raise ValueError("invalid calibrated scores")
        j = int(scores.argmax())
        result.update(
            index=j,
            frame=frames[j],
            caption=proposal["options"][j]["text"],
            cosine=float(cos[j]),
            role_margin=float(margins[j]),
            ranking_score=float(scores[j]),
            verified=False,
        )
        return result
