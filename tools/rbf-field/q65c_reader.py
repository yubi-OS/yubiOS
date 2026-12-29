"""Q65c. Estimate sender bias from the two matched keys in the supplied menu.

Uses the frozen Q56, Q64b, Q65 and Q65b parameters. Neither the opposite
report nor any evidence outside this observation and its keys is available.
"""

import numpy as np
from q54_decoder import unit
from q55_frames import PEOPLE
from q55b_generate import phrase
from q56_select import WEIGHT
from q60_head import _menu
from q65_reader import FIELD_GAIN, VERBS
from q65_reader import Reader as Original
from q65b_reader import Reader as WithSpecialist


def role_field(prior, fields, low):
    """Use the query's regime for all three readings, including the keys."""
    order = np.clip(fields[39], -1.0, 1.0)
    direct = fields[:16] + 0.5 * order * fields[16:32]
    return (2 * prior + direct) * (2 / 3) if low else 0.5 * prior + direct


def predicates(fields, specialist, low, width):
    target = fields[32:38]
    if low:
        if width == 29:
            return specialist
        return 0.5 * specialist + 0.25 * (target + fields[40:])
    return target + 0.5 * specialist if width == 29 else target


def combine(other, margins, stock, low):
    """The narrow menu offers only one candidate in the reversed direction.

    If stock also chose it under competition, bound its non-role disadvantage.
    The role comparison can still overrule stock. No other score is clipped.
    """
    role_gain = FIELD_GAIN[0]
    scores = other + role_gain * margins
    bonus = 0.0
    if len(scores) == 9 and not low and stock == 5:
        bonus = max(0.0, float(other.max() - other[5] - role_gain))
        scores[5] += bonus
    if not np.isfinite(scores).all():
        raise ValueError("invalid Q65c score")
    return scores, bonus


def _margins(roles, frames):
    return np.array(
        [
            roles[PEOPLE.index(f["actor"])] - roles[PEOPLE.index(f["recipient"])]
            for f in frames
        ]
    )


class Reader(WithSpecialist):
    def _read(self, x):
        _, main, cross = self.evidence(x)
        return main + cross, (x - self.center) @ self.fields + self.intercept

    def select(self, row, proposal, vectors):
        # Q65 validates vectors and the complete wide menu, protects near
        # matches and dispatches other routes without applying a sender lock.
        result = Original.select(self, row, proposal, vectors)
        if proposal["route"] == "event":
            opts = proposal["options"]
            if len(opts) == 9:
                _menu(proposal)
            if len(opts) in (9, 29) and not any(
                all(opts[i]["text"] == phrase(opts[i]["frame"], style) for i in (0, 5))
                for style in ("active", "passive")
            ):
                raise ValueError("expected matched sender keys")
        if result["reason"] != "field-fusion":
            return dict(result, selector="q65c")
        x, keys = unit(row)[0], unit(vectors)
        cos = keys @ x
        frames = [o["frame"] for o in opts]
        prior, fields = self._read(x)
        low = result["proposal_score"] < 0.5
        midpoint = np.mean(
            [role_field(*self._read(keys[i]), low) for i in (0, 5)], axis=0
        )
        correction = midpoint * (0.5 if low else 0.25)
        roles = role_field(prior, fields, low) - correction
        verbs = predicates(fields, (x - self.center) @ self.specialist, low, len(opts))
        stock = int(np.argmax(cos + WEIGHT / 2 * _margins(prior, frames)))
        margins = _margins(roles, frames)
        other = (
            cos
            + FIELD_GAIN[1] * np.array([verbs[VERBS.index(f["verb"])] for f in frames])
            + FIELD_GAIN[2]
            * result["sign_margin"]
            * np.array([1 if f["negative"] else -1 for f in frames])
        )
        scores, bonus = combine(other, margins, stock, low)
        j = int(scores.argmax())
        return dict(
            result,
            selector="q65c",
            index=j,
            frame=frames[j],
            caption=opts[j]["text"],
            cosine=float(cos[j]),
            role_margin=float(margins[j]),
            ranking_score=float(scores[j]),
            role_correction=float(_margins(correction, [frames[j]])[0]),
            stock_index=stock,
            reverse_bonus=bonus,
            low_competition=bool(low),
            verified=False,
        )
