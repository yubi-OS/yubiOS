"""Q21. Certify a frozen linear panel's sign over every unanswered binary field."""
import math


def certificate(prior, weights, answers, *, by_weight=True):
    """Return tight real score bounds and the next question, without access to gold.

    Entries in weights have a deterministic panel order. True contributes w,
    false contributes zero. Null or omitted is unknown, even for negative w.
    """
    if not isinstance(answers, dict) or set(answers) - set(weights):
        raise ValueError("answer outside frozen panel")
    if any(v is not None and type(v) is not bool for v in answers.values()):
        raise ValueError("answers must be true, false or null")
    if not math.isfinite(prior) or not all(map(math.isfinite, weights.values())):
        raise ValueError("nonfinite score")
    unknown = [k for k in weights if answers.get(k) is None]
    known = [w for k, w in weights.items() if answers.get(k)]
    width = math.fsum(abs(w) for w in weights.values())
    remaining = math.fsum(abs(weights[k]) for k in unknown)
    lo = math.fsum([prior, *known, *(min(0., weights[k]) for k in unknown)])
    hi = math.fsum([prior, *known, *(max(0., weights[k]) for k in unknown)])
    # Leave near-zero partials open to protect the downstream floating sum.
    guard = 8 * (len(weights)+1) * math.ulp(max(1., abs(prior) + width))
    side = None
    if not unknown:
        side = int(prior + sum(known) > 0)
    elif lo > guard:
        side = 1
    elif hi < -guard or (prior == 0 and all(w <= 0 for w in weights.values())):
        side = 0
    if by_weight:
        unknown.sort(key=lambda k: -abs(weights[k]))
    return dict(lower=lo, upper=hi, side=side,
                next_question=unknown[0] if side is None else None,
                remaining_weight=remaining, panel_weight=width,
                resolved=len(weights)-len(unknown), size=len(weights))
