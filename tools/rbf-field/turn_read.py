"""Rebuild the projected score and controls from public inner products only."""

from pathlib import Path

import numpy as np
from nexus_field import BOTH, ORIGINAL, digest, load, read
from powers_read import score
from q56_select import ANCHOR
from turn_field import field, inputs
from turn_select import EPS

ARMS = ("q56", "matched", "projected")
ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/turn"


def parts(g, h, keys):
    # h[:,0] is the uncentered two-channel head on the source.
    # h[:,1:15] applies the same axes and the SAME source voice to each key.
    # h[:,15] uses the global mean in the original model, not its unit pole.
    k = g[:, 0, keys].mean(1)
    norm2 = g[:, keys, :][:, :, keys].mean((1, 2))
    center = h[:, keys].mean(1)
    proj = np.divide(k, norm2, where=norm2 > EPS, out=np.zeros_like(k))
    point = h[:, 0] - proj[:, None] * center
    bad = norm2 <= EPS
    point[bad] = h[bad, 0] - h[bad, 15]
    return point, h[:, 0] - center, norm2


def channels(root, g, obs):
    lock = load(root / "head.json")
    if (
        digest(root / "head.npz") != lock["matrix"]
        or digest(root / "capture.json") != lock["capture"]
    ):
        raise ValueError("head or capture changed")
    with np.load(root / "head.npz", allow_pickle=False) as data:
        h = data["h"]
    if h.shape != (len(g), 16, 2) or not np.isfinite(h).all():
        raise ValueError("projected features")
    core = g[:, 0, 1:10]
    anchor = core.max(1) >= ANCHOR
    global_terms = h[:, 0] - h[:, 15]
    offset = np.array([o["offset"] for o in obs])
    if not np.allclose(
        np.where(anchor, 0, global_terms.sum(1)), 2 * offset, atol=1e-12, rtol=0
    ):
        raise ValueError("Q56 decomposition")
    return h, anchor, offset


def readout(root, controls=False):
    obs = load(root / "observations.json")
    g = read(root)
    if len(g) != len(obs) or any(
        o["gram"] != i or o["route"] != "event" for i, o in enumerate(obs)
    ):
        raise ValueError("event cohort required")
    h, anchor, offset = channels(root, g, obs)
    frozen = np.array([o["choices"]["q56"] for o in obs])
    old, prev, _ = score(g, offset, frozen)
    forward = ORIGINAL[0]
    best = np.array(forward)[g[:, 0, forward].argmax(1)] - 1
    a, b = BOTH
    pair, subtract, norm2 = parts(g, h, a + b)
    prior = prev["cosine"]
    raw = pair.sum(1)
    gaps = {"q56": prev["q56"], "matched": prev["matched"], "projected": prior + raw}
    if controls:
        gaps.update(
            cosine=prior,
            subtract=prior + subtract.sum(1),
            matched_projected=prev["mean"] + raw,
            no_voice=prior + pair[:, 0],
            residual_only=raw,
            forward_only=prior + parts(g, h, a)[0].sum(1),
            global_only=2 * offset,
        )
        for j in (1, 2, 4):
            gaps[f"pairs_{j}"] = prior + parts(g, h, a[:j] + b[:j])[0].sum(1)
        # Rotate before summing. This is a controlled score intervention.
        for j in range(8):
            z = (pair[:, 0] + 1j * pair[:, 1]) * np.exp(1j * np.pi * j / 4)
            gaps[f"phase_{j}"] = prior + z.real + z.imag
        for j in range(-2, 3):
            gaps[f"gain_{j}"] = prior + np.exp2(j / 2) * raw
        # These tests put a signed correction on the terminal field only.
        for label, split in (("original", ORIGINAL), ("balanced", BOTH)):
            data = inputs(g, split)
            for gain in (0, 0.5, 1):
                for f in (1, np.sqrt(8), 8):
                    if label == "balanced" and f != 1:
                        continue
                    suffix = f"{label}_{gain:g}_{f:.4g}"
                    distance = (
                        -field(
                            data, np.log(f), np.diff(np.exp2(np.arange(15) / 2)), gain
                        )
                        / 128
                    )
                    gaps["field_" + suffix] = distance
                    gaps["corrected_" + suffix] = distance + raw
    for name, value in gaps.items():
        if name not in ("q56", "matched"):
            gaps[name] = np.where(anchor | (norm2 <= EPS), prev["q56"], value)
    picks = {
        name: np.where(abs(m) <= EPS, frozen, np.where(m > 0, best, 5))
        for name, m in gaps.items()
    }
    if any(not np.array_equal(old[name], picks[name]) for name in ("q56", "matched")):
        raise ValueError("historical selector drift")
    return obs, picks, gaps
