"""Offline prior sensitivity on the sealed Powers and Nexus Gram matrices.

No labels or learned parameters. F is mass per B caption / mass per A caption.
All thresholds denote a tie in terminal direction mass, not an accuracy target.
"""

import json
import sys
from pathlib import Path

import numpy as np
from nexus_field import (
    BOTH,
    COPIES,
    ORIGINAL,
    SIX,
    digest_text,
    dot,
    load,
    logsum,
    read,
)

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
LN2 = np.log(2)


def inputs(gram, split):
    a, b = split
    ix = a + b
    # Subtract the same constant from every key score for conditioning.
    return gram[:, 0, ix] - 1, gram[:, ix, :][:, :, ix] - 1, len(a)


def field(data, t, h, gain=1, slope=False):
    """Log odds at log ratio t. Each increment uses (1-gain)*source + gain*mean."""
    q, g, k = data
    z = q.copy()
    z[:, k:] += np.broadcast_to(t, len(z))[:, None]
    if slope:
        u = np.zeros_like(z)
        u[:, k:] = 1
    for step in h:
        w = np.exp(z - logsum(z)[:, None])
        if slope:
            dw = w * (u - dot(w, u)[:, None])
            u += step * gain * np.einsum("bij,bj->bi", g, dw)
        z += step * ((1 - gain) * q + gain * np.einsum("bij,bj->bi", g, w))
    la, lb = logsum(z[:, :k]), logsum(z[:, k:])
    if not slope:
        return lb - la
    return lb - la, dot(u[:, k:], np.exp(z[:, k:] - lb[:, None])) - dot(
        u[:, :k], np.exp(z[:, :k] - la[:, None])
    )


def crossings(data, h, gain=1):
    """Bracket in natural-log space. Static ties have a closed expression."""
    q, _, k = data
    s = 1 + sum(h)
    if gain == 0:
        return logsum(s * q[:, :k]) - logsum(s * q[:, k:])
    # The moving state is a convex combination of unit vectors.
    middle = np.log(k / (q.shape[1] - k))
    low, high = np.full(len(q), middle - 2 * s - 1), np.full(len(q), middle + 2 * s + 1)
    for _ in range(52):
        mid = (high + low) / 2
        left = field(data, mid, h, gain) > 0
        low, high = np.where(left, low, mid), np.where(left, mid, high)
    return (low + high) / 2


def terms(gram, t, h):
    """Independent uncentered singleton decomposition at the observed tie."""
    first, singleton = ORIGINAL
    q = gram[:, 0, first].copy()
    b = gram[:, 0, singleton[0]].copy()
    aa = gram[:, first, :][:, :, first]
    ab = gram[:, first, singleton[0]]
    start = b - logsum(q) + np.log(len(first))
    spread = np.zeros_like(t)
    reinforce, correction = spread.copy(), spread.copy()
    history = []
    for step in h:
        loga = logsum(q)
        old = q - loga[:, None]
        w = np.exp(old)
        p = 1 / (1 + np.exp(loga - b - t))
        history.append(p)
        m = np.einsum("bij,bj->bi", aa, w)
        norm = dot(w, m)
        inner = dot(w, ab)
        spread += step * (1 - norm) / 2
        reinforce += step * (p - 0.5) * (1 + norm - 2 * inner)
        q += step * ((1 - p[:, None]) * m + p[:, None] * ab)
        b += step * ((1 - p) * inner + p)
        correction += dot(w, old - (q - logsum(q)[:, None]))
    cost = np.log(len(first)) - t
    err = cost - (start + spread + reinforce - correction)
    if np.max(abs(err)) > 1e-8:
        raise ArithmeticError("singleton decomposition")
    return {
        "initial": start / LN2,
        "dispersion": spread / LN2,
        "reinforcement": reinforce / LN2,
        "kl_subtracted": correction / LN2,
        "total": cost / LN2,
        "max_preterminal_mass": np.max(history, axis=0),
        "residual": abs(err),
    }


def report():
    bank = [ROOT / "powers", ROOT / "nexus"]
    gram = np.concatenate([read(path) for path in bank])
    roster = {digest_text(r["text"]): r["panel"] for r in load(bank[1] / "panel.json")}
    obs = sorted(load(bank[1] / "observations.json"), key=lambda o: o["gram"])
    names = ["powers"] * 512 + [roster[o["key"]] for o in obs]
    if len(gram) != len(names) or len(gram) != 864 or len(roster) != len(obs):
        raise ValueError("panel length")
    panels = {name: np.array(names) == name for name in ("powers", "primary", "factor")}
    data = inputs(gram, ORIGINAL)
    h = np.diff(np.exp2(np.arange(15) / 2))
    result = {
        "panels": {
            name: {"n": int(mask.sum()), "cases": {}} for name, mask in panels.items()
        }
    }
    threshold = crossings(data, h)
    decomposition = terms(gram, threshold, h)
    sweep = []
    min_slope = np.inf
    for j in range(97):
        logit, slope = field(data, LN2 * j / 32, h, slope=True)
        sweep.append(logit)
        min_slope = min(min_slope, float(slope.min()))
    y = np.stack(sweep)
    if (
        min_slope <= 0
        or np.any(np.diff(y, axis=0) <= 0)
        or not np.array_equal(y > 0, (LN2 * np.arange(97)[:, None] / 32) > threshold)
    ):
        raise ArithmeticError("observed non-monotonicity")
    result["grid"] = {
        "bits_per_tick": 1 / 32,
        "ticks": [0, 96],
        "min_sampled_slope": min_slope,
    }
    for name, mask in panels.items():
        part = result["panels"][name]
        part["reverse_by_tick"] = np.sum(y[:, mask] > 0, axis=1).tolist()
        part["within_eighth_bit"] = int(
            np.sum(abs(threshold[mask] / LN2 - 1.5) <= 0.125)
        )
        part["mean_bits"] = {
            a: float(np.mean(v[mask]))
            for a, v in decomposition.items()
            if a not in {"residual", "max_preterminal_mass"}
        }
        part["below_half_until_last"] = int(
            np.sum(decomposition["max_preterminal_mass"][mask] < 0.5)
        )
    result["max_identity_error"] = float(decomposition["residual"].max())
    for tag, split, steps, gain in [
        ("original", ORIGINAL, h, 1),
        ("static", ORIGINAL, h, 0),
        ("half_gain", ORIGINAL, h, 0.5),
        ("quarter_gain", ORIGINAL, h, 0.25),
        ("double", ORIGINAL, np.diff(np.exp2(np.arange(8))), 1),
        ("quarter_octave", ORIGINAL, np.diff(np.exp2(np.arange(29) / 4)), 1),
        ("reverse_steps", ORIGINAL, h[::-1], 1),
        ("stop64", ORIGINAL, h[:-2], 1),
        ("stop256", ORIGINAL, np.diff(np.exp2(np.arange(17) / 2)), 1),
        ("six_vs_one", SIX, h, 1),
        ("copies", COPIES, h, 1),
        ("matched", BOTH, h, 1),
    ]:
        setting = inputs(gram, split)
        t = threshold if tag == "original" else crossings(setting, steps, gain)
        residual, slope = field(setting, t, steps, gain, True)
        midpoint = field(setting, LN2 * 1.5, steps, gain)
        if abs(residual).max() > 1e-8 or slope.min() <= 0:
            raise ArithmeticError(tag)
        for name, mask in panels.items():
            f = np.exp(t[mask])
            result["panels"][name]["cases"][tag] = {
                "threshold_p05_median_p95": np.quantile(f, [0.05, 0.5, 0.95]).tolist(),
                "median_slope": float(np.median(slope[mask])),
                "reverse_at_sqrt8": int(np.sum(midpoint[mask] > 0)),
            }
    # Replicating all A captions shifts the crossing by 1 bit unless their
    # individual masses are halved. Test the entire trajectory's end at the tie.
    doubled = inputs(gram, (ORIGINAL[0] * 2, ORIGINAL[1]))
    err = abs(field(doubled, threshold + LN2, h)).max()
    if err > 1e-8:
        raise ArithmeticError("duplication")
    result["max_doubled_logit_residual"] = float(err)
    return result


if __name__ == "__main__":
    json.dump(report(), sys.stdout, sort_keys=True, allow_nan=False, indent=2)
    print()
