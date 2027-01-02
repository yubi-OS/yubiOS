"""Independent Q59 fusion check using full coordinates and squared distances.

The evaluator supplies the sealed captions. No labels, other reports, compact
Gram matrices, fitted fusion scores or cached reader selections enter the check.
"""

from pathlib import Path

import numpy as np
from nexus_blind import Offline, mirror, prep
from q55_frames import PEOPLE
from q55_freeze import digest
from q56v_acquire import verify as checkpoint
from turn_select import Projected


def normalize(rows):
    x = np.asarray(rows, dtype=np.float64)
    n = np.linalg.norm(x, axis=-1, keepdims=True)
    if x.shape[-1] != 1024 or not np.isfinite(n).all() or np.any(n < 1e-8):
        raise ValueError("bad full-coordinate input")
    return x / n


def transform(x, pole, power):
    """Lift to (x,1), mix the axial and last coordinates, divide by the last.

    In the plane of (height, last coordinate), use [[c,-s],[-s,c]].
    Since c²-s²=1, changing the sign of s gives the inverse. This form
    leaves both poles defined and needs no matrix of pairwise scores.
    """
    if not np.isfinite(power) or power <= 0:
        raise ValueError("invalid dilation")
    c = (power + 1 / power) / 2
    s = (power - 1 / power) / 2
    h = (x @ pole)[:, None]
    return (x + ((c - 1) * h - s) * pole) / (c - s * h)


def median(keys):
    if keys.shape != (9, 1024):
        raise ValueError("expected nine original keys")
    i, j = np.triu_indices(9, k=1)
    value = np.median(np.sum((keys[i] - keys[j]) ** 2, axis=1))
    if not np.isfinite(value) or value < 1e-12:
        raise ValueError("degenerate chord scale")
    return value


def read(row, group, bank, head, pole):
    options = group["options"]
    names = [o["text"] for o in options]
    swapped = mirror(group)
    if len(swapped) != 6 or len(set(names)) != 9:
        raise ValueError("expected six literal swaps and nine distinct options")
    x = normalize(row)
    keys = normalize([bank[t] for t in names])
    forward = [i for i, o in enumerate(options) if o["frame"] == options[0]["frame"]]
    center = np.vstack((keys[forward], normalize([bank[t] for t in swapped]))).mean(0)
    if center @ center <= 1e-12:
        raise ValueError("degenerate projected reader")
    coefficient = np.linalg.lstsq(center[:, None], x, rcond=None)[0][0]
    residual = x - coefficient * center
    voice = (x - head.mean) @ head.voice + head.offset
    axes = head.axes[0] + voice * head.axes[1]
    scores = residual @ axes
    a, b = (PEOPLE.index(options[0]["frame"][k]) for k in ("actor", "recipient"))
    distances = np.sum((x - keys) ** 2, axis=1)
    best = int(np.argmin(np.where(np.arange(9) == 5, np.inf, distances)))
    projected = (distances[5] - distances[best]) / 2 + 0.05 * (scores[a] - scores[b])

    points = np.vstack((x, keys))
    moved = transform(points, pole, 2.0)
    inverse_error = np.max(np.abs(transform(moved, pole, 0.5) - points))
    scale = median(keys) / median(moved[1:])
    d = np.sum((moved[0] - moved[1:]) ** 2, axis=1)
    # The literal pair uses index zero even if another forward caption wins.
    fused = projected + 0.5 * scale * (d[5] - d[0]) / 2
    if (
        not np.isfinite([projected, fused]).all()
        or min(abs(projected), abs(fused)) <= 1e-12
    ):
        raise ValueError("undefined or tied directional margin")
    return projected, fused, best, inverse_error


def verify(root, weights, choices):
    root, weights = Path(root), Path(weights)
    src, groups, bank, _ = prep(root)
    ids = {digest(t) for t in src}
    if (
        not ids
        or ids != groups.keys()
        or (choices is not None and ids != choices.keys())
    ):
        raise ValueError("incomplete fusion comparison")
    head = checkpoint(weights)
    pole = normalize(head.mean)
    runtime, offline = Projected(weights), Offline(bank)
    changes = reverse = 0
    max_error = max_inverse = 0.0
    for text, row in src.items():
        key = digest(text)
        group = groups[key]
        opts = group["options"]
        vectors = np.stack([bank[o["text"]] for o in opts])
        result = runtime.select(row, group, vectors, embeddings=offline)
        if "fallback" in result or result["verified"]:
            raise ValueError("expected unverified projection without fallback")
        projected, fused, best, inverse = read(row, group, bank, head, pole)
        if result["index"] != (best if projected > 0 else 5):
            raise ValueError("projected direction or caption mismatch")
        max_error = max(max_error, float(abs(result["direction_gap"] - projected)))
        max_inverse = max(max_inverse, float(inverse))
        caption = opts[best if fused > 0 else 5]["text"]
        if choices is not None and choices[key]["fusion"] != caption:
            raise ValueError("fusion direction or caption mismatch")
        changes += int((projected > 0) != (fused > 0))
        reverse += int(fused < 0)
    if max_error > 1e-11 or max_inverse > 1e-11:
        raise ValueError("full-coordinate replay drift")
    return {
        "rows": len(src),
        "fusion_checked": len(src) if choices is not None else 0,
        "changes_from_projected": changes,
        "reverse": reverse,
        "max_projected_gap_error": max_error,
        "max_inverse_error": max_inverse,
    }
