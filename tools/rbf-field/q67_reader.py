"""Opt-in Q67c controls on SSM event menus. No gold, source text or opposite query."""

import numpy as np
from followup_expansion_paired import gate
from q54_decoder import unit
from q56_select import ANCHOR, WEIGHT, Selector
from q65_reader import FIELD_GAIN, VERBS
from q65c_reader import _margins, predicates
from q65e_reader import fields
from q67_trace import commit, frame


def support(frames, narrow, target):
    """Require both actor orders for the narrow frame and the signed forecast."""
    f = narrow["frame"]
    prediction = dict(
        f,
        verb=VERBS[int(np.argmax(target[:6]))],
        negative=bool(narrow["sign_margin"] > 0),
    )
    return all(
        g in frames and dict(g, actor=g["recipient"], recipient=g["actor"]) in frames
        for g in (f, prediction)
    )


def perturbation_safe(scores, bounds, winner):
    """Local certificate under supplied simultaneous absolute score bounds."""
    s, e = np.asarray(scores, dtype=float), np.asarray(bounds, dtype=float)
    if (
        s.ndim != 1
        or e.shape != s.shape
        or type(winner) is not int
        or not 0 <= winner < len(s)
        or (e < 0).any()
        or not np.isfinite(e).all()
        or not np.isfinite(s).all()
    ):
        raise ValueError("invalid component bound or winner")
    others = np.arange(len(s)) != winner
    return bool(np.all(s[winner] - s[others] > e[winner] + e[others]))


def proposal(texts):
    if len(texts) not in (9, 29) or len(set(texts)) != len(texts):
        raise ValueError("ordered nine or 29 required")
    return {
        "route": "event",
        "options": [{"text": t, "frame": frame(t)} for t in texts],
    }


def score(reader, row, texts, vectors):
    """One paid menu. Compare the frozen reader, prefix control and hypothesis."""
    p = proposal(texts)
    base = reader.select(row, p, vectors)
    small = (
        base
        if len(texts) == 9
        else reader.select(row, proposal(texts[:9]), vectors[:9])
    )
    frames = [o["frame"] for o in p["options"]]
    reason = gate(reader, row, small, frames[:9])
    x = unit(row)[0]
    cos = unit(vectors) @ x
    stock = Selector.select(reader, row, p, vectors)["index"]
    j = base["index"]
    picks = {"q56": stock, "q65e": j, "prefix": j, "guarded": j, "contrast": j}
    scores = {
        "cosine_delta": (cos - cos[j]).tolist(),
        "anchor_gap": float(cos.max() - ANCHOR),
        "gate": reason,
    }
    if base["reason"] != "field-fusion":
        return picks, dict(scores, near_match=True)
    a = frames[0]["actor"]
    same = np.array([f["actor"] == a for f in frames])
    prior, old = reader._read(x)
    low = base["low_competition"]
    shared, local, target = fields(reader.construction, x)
    paired = support(frames[:9], small, target)
    z = x - reader.center
    v = predicates(old, z @ reader.specialist, low, len(frames))
    d = old[32:38] + (z @ reader.pair["delta"] + reader.pair["bias"])[:6]
    v = 0.5 * (v + (0.25 if low else 0.5) * (d - v) + target[:6])
    vi = np.array([VERBS.index(f["verb"]) for f in frames])
    polarity = np.array([1 if f["negative"] else -1 for f in frames])
    logits = (
        cos + FIELD_GAIN[1] * v[vi] + FIELD_GAIN[2] * base["sign_margin"] * polarity
    )
    reference = cos + WEIGHT / 2 * _margins(prior, frames)
    role = _margins(shared, frames[:1])[0] + 1.5 * _margins(local, frames[:1])[0]

    def sender(width):
        f, r = same[:width], reference[:width]
        gap = (r[f].max() - r[~f].max()) / (WEIGHT / 2)
        value = float(role + (4 if low else 0.5) * gap)
        return bool(value > 0 if value else f[r.argmax()]), value

    def best(logit, first):
        return int(np.argmax(np.where(same == first, logit, -np.inf)))

    standard, full_gap = sender(len(texts))
    prefix, prefix_gap = sender(9)
    if best(logits, standard) != j or not np.isclose(
        abs(full_gap), base["role_margin"], atol=1e-10, rtol=0
    ):
        raise ValueError("Q65e reconstruction mismatch")
    guard = prefix if paired else standard
    picks["prefix"] = best(logits, prefix)
    picks["guarded"] = best(logits, guard)
    # Additional, separately scored diagnostic. Use the trained proposal head
    # only on competing reports. Cap the discount at half of one verb unit.
    contrast = logits - (
        0 if low else 0.5 * FIELD_GAIN[1] * np.clip(old[40:][vi], 0, 1)
    )
    picks["contrast"] = best(contrast, guard)
    if len(texts) == 9 and (picks["prefix"] != j or picks["guarded"] != j):
        raise AssertionError("nine-offer identity control")

    def relative(values, index):
        return (values - values[index]).tolist()

    return picks, dict(
        scores,
        paired=paired,
        competition_gap=base["proposal_score"] - 0.5,
        sign=base["sign_margin"],
        role=full_gap,
        prefix_role=prefix_gap,
        same=same.tolist(),
        logits=relative(logits, j),
        contrast=relative(contrast, picks["contrast"]),
        reference=relative(reference, int(np.argmax(reference))),
    )


def acquire(reader, row, texts, lookup, *, arm="guarded"):
    """Only request extension keys after a prefix-only decision. Commit before return."""
    if arm not in ("q56", "q65e", "prefix", "guarded", "contrast"):
        raise ValueError("unknown reader")
    if not texts:
        return None, 0, "unrouted"
    if len(texts) != 29:
        raise ValueError("expected complete candidate list")
    bank = dict(lookup(texts[:9]))
    picks, info = score(reader, row, texts[:9], np.stack([bank[t] for t in texts[:9]]))
    cost = 9
    if info["gate"] in ("competition", "unsupported", "one_sided"):
        bank.update(lookup(texts[9:]))
        picks, _ = score(reader, row, texts, np.stack([bank[t] for t in texts]))
        cost = 29
    return commit(texts[:cost], picks[arm]), cost, info["gate"]
