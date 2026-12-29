"""Q65d confirmation. A contested wide reference cannot veto a candidate."""

import numpy as np
from q54_decoder import unit
from q63_predicate import Predicate
from q65_reader import FIELD_GAIN, VERBS
from q65c_reader import _margins, predicates, role_field
from q65d_reader import Reader as Registered


class Reader(Registered):
    def __init__(self, weights, file=None):
        super().__init__(weights, file)
        self.refit = Predicate(weights, "wide").matched()

    def select(self, row, proposal, vectors):
        base = super().select(row, proposal, vectors)
        result = dict(base, selector="q65d-confirm")
        if not base.get("sender_locked") or len(proposal["options"]) == 9:
            return result
        # Both references rank the same observation and the same 29 keys.
        ref = self.refit.select(row, proposal, vectors)
        result["refit_index"] = ref["index"]
        if ref["frame"]["actor"] == base["frame"]["actor"]:
            return result
        # Reconstruct exactly the registered pre-veto score. The refit is
        # allowed to remove a constraint, never to contribute a verb or sign.
        opts = proposal["options"]
        frames = [o["frame"] for o in opts]
        x, keys = unit(row)[0], unit(vectors)
        z = x - self.center
        prior, fields = self._read(x)
        mid = np.mean([role_field(*self._read(keys[i]), False) for i in (0, 5)], axis=0)
        correction = mid * 0.25
        margins = _margins(role_field(prior, fields, False) - correction, frames)
        target = fields[32:38] + (z @ self.pair["delta"] + self.pair["bias"])[:6]
        verbs = 0.5 * predicates(fields, z @ self.specialist, False, 29) + 0.5 * target
        cos = keys @ x
        scores = (
            cos
            + FIELD_GAIN[0] * margins
            + FIELD_GAIN[1] * np.array([verbs[VERBS.index(f["verb"])] for f in frames])
            + FIELD_GAIN[2]
            * base["sign_margin"]
            * np.array([1 if f["negative"] else -1 for f in frames])
        )
        if not np.isfinite(scores).all():
            raise ValueError("invalid confirmation score")
        j = int(scores.argmax())
        return dict(
            result,
            index=j,
            frame=frames[j],
            caption=opts[j]["text"],
            sender_locked=False,
            cosine=float(cos[j]),
            ranking_score=float(scores[j]),
            role_margin=float(margins[j]),
            role_correction=float(_margins(correction, [frames[j]])[0]),
        )
