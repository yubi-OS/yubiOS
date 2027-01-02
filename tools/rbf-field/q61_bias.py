"""Post hoc order diagnosis only. Reference keys never enter the selector."""

from collections import defaultdict

import numpy as np
from q54_decoder import unit
from q55_freeze import digest
from q61_sources import carrier


def summarize(margins):
    raw = np.asarray(margins, dtype=float)
    if raw.ndim != 2 or raw.shape[1] != 2 or not np.isfinite(raw).all():
        raise ValueError("paired margins required")
    # Each margin favors its own observed order. Reverse the second sign
    # to express both assignments in the first report's coordinates.
    b = (raw[:, 0] - raw[:, 1]) / 2
    s = (raw[:, 0] + raw[:, 1]) / 2
    return {
        "pairs": len(raw),
        "positive": int((raw > 0).sum()),
        "both": int((s > np.abs(b)).sum()),
        "neither": int((s <= -np.abs(b)).sum()),
        "separation_positive": int((s > 0).sum()),
        "mean_separation": float(np.mean(s)),
        "mean_abs_bias": float(np.mean(abs(b))),
    }


def report(rows, vectors, model):
    bias = unit(model.target.reshape(2, -1))
    offset = bias[0] - bias[1]
    parts = defaultdict(list)
    for r in rows:
        if len(r["spans"]) != 2:
            continue
        h = digest(r["text"])
        s = tuple(digest(carrier(r["text"], *span)) for span in r["spans"])
        key = (r["family"], *sorted(s))
        a, b = unit(np.stack([vectors[h + "/0"], vectors[h + "/1"]]))
        u, v = unit(np.stack([vectors[t] for t in s]))
        raw = float((a - b) @ (u - v))
        parts[key].append((s, raw, raw - float(offset @ (u - v))))
    if any(
        len(group) != 2 or group[0][0] != group[1][0][::-1] for group in parts.values()
    ):
        raise ValueError("missing partner")
    m = np.array([[e[1:] for e in group] for group in parts.values()])
    if not np.allclose(m[:, :, 0].sum(1), m[:, :, 1].sum(1), rtol=0, atol=1e-12):
        raise ValueError("changed separation")
    return {
        "original": summarize(m[:, :, 0]),
        "reference_offset_removed": summarize(m[:, :, 1]),
        "offset_length": float(np.linalg.norm(offset)),
    }
