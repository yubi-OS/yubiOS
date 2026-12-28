"""Paired log scores on one frozen proposal list. No labels or sibling rows."""

import numpy as np
from nexus_field import BOTH, ORIGINAL, lens, load, read, scale

ARMS = ("q56", "matched")
EPS = 1e-12


def score(gram, offset, frozen):
    """Return original-list indices, margins oriented toward the first proposal and checks.

    Mirror captions are auxiliary keys. They are never additional output options.
    Each score for row i depends solely on the observation and candidates in row i.
    """
    if gram.shape != (len(offset), 16, 16) or not np.isfinite(gram).all():
        raise ValueError("input dimensions or values")
    left, right = BOTH
    forward = ORIGINAL[0]
    raw = lens(gram, 1)
    best = np.array(forward)[raw[:, 0, forward].argmax(1)] - 1
    # A side change only, always keeping the original strongest caption on that side.
    gaps = {}
    residual = {}
    for tag, power in (("", 1), ("_half", np.sqrt(2)), ("_two", 2)):
        g = lens(gram, power)
        multiplier = scale(raw) / scale(g)
        z = (g[:, 0, :] - 1) * multiplier[:, None]
        a, b = z[:, left], z[:, right]
        pure = z[:, forward].max(1) - z[:, 6]
        pair = a[:, 0] - b[:, 0]
        matched = (a - b).mean(1)
        gaps.update(
            {
                k + tag: v
                for k, v in {
                    "q56": pure + 2 * offset,
                    "cosine": pure,
                    "pair": pair,
                    "pair_head": pair + 2 * offset,
                    "mean": matched,
                    "matched": matched + 2 * offset,
                }.items()
            }
        )
        # Exact positive ratios in log space for all six wordings.
        A, B = np.exp(128 * a), np.exp(128 * b)
        D, E, F = A * B, A / B, B / A
        if not (np.all(D > 0) and np.all(np.isfinite(F)) and np.all(np.isfinite(E))):
            raise ArithmeticError("use log scores for ratios outside float range")
        q = np.log(E).mean(1) / 128
        residual[tag or "native"] = {
            "ratio_margin": float(np.max(abs(matched - q))),
            "recover_A_relative": float(np.max(abs(np.sqrt(D * E) / A - 1))),
            "recover_B_relative": float(np.max(abs(np.sqrt(D * F) / B - 1))),
            "log_reciprocal": float(np.max(abs(np.log(E) + np.log(F)))),
            "ratio_product": float(np.max(abs(E * F - 1))),
            "summed_amount": float(np.max(abs((A / (A + B) + B / (A + B)).sum(1) - 6))),
        }
    if max(max(v.values()) for v in residual.values()) > 1e-10:
        raise ArithmeticError("ratio identity")
    choices = {
        k: np.where(abs(v) <= EPS, frozen, np.where(v > 0, best, 5))
        for k, v in gaps.items()
    }
    if not np.array_equal(choices["q56"], frozen):
        raise ArithmeticError("baseline mismatch")
    return choices, gaps, residual


def readout(root):
    obs = load(root / "observations.json")
    gram = read(root)
    if len(obs) != len(gram) or any(
        o["gram"] != i or o["route"] != "event" for i, o in enumerate(obs)
    ):
        raise ValueError("this frozen cohort requires all event routes")
    offset = np.array([o["offset"] for o in obs])
    frozen = np.array([o["choices"]["q56"] for o in obs])
    return obs, *score(gram, offset, frozen)
