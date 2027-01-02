"""Reference-only S2-S8 checks. Public replay uses two PC scores and binary codes.

Run powers_chart.py work55 work56 powrun to write chart.npz and chart.json.
Run powers_chart.py powrun to recompute the summary from the compact chart.
"""

import hashlib
import itertools
import json
import sys
from pathlib import Path

import numpy as np

DEPTH = 16


def frame(ref, query):
    """Fit all axes, eigenvector signs and strict thresholds on reference rows."""
    mean = ref.mean(0)
    centered = ref - mean
    values, vectors = np.linalg.eigh(centered.T @ centered)
    if values[-DEPTH] <= 0:
        raise ValueError("insufficient chart rank")
    axes = vectors[:, -DEPTH:][:, ::-1]
    axes *= np.sign(axes[np.argmax(abs(axes), axis=0), np.arange(DEPTH)])
    scores = np.vstack([centered @ axes, (query - mean) @ axes])
    bits = scores > np.median(scores[: len(ref)], axis=0)
    return {
        "code": (bits @ (1 << np.arange(DEPTH - 1, -1, -1))).astype(np.uint16),
        "plane": scores[:, :2],
        "native": np.argmax(query @ ref.T, axis=1),
        "variance": values[-2:].sum() / values.sum(),
    }


def counts(code):
    return [len(np.unique(code >> (DEPTH - d))) for d in range(DEPTH + 1)]


def focus(n):
    for d, (a, b) in enumerate(itertools.pairwise(n)):
        if b * b < 2 * a * a:
            return d
    return len(n) - 1


def gallery(ref, query, native, d):
    """Probe all occupied prefixes at radius 0 and 1. No label lookups."""
    r, q = ref >> (DEPTH - d), query >> (DEPTH - d)
    dist = np.bitwise_count(q[:, None] ^ r[None, :])
    minimum = dist.min(1)
    # Exact expected reach under permutation of the native-neighbour assignments.
    assigned = dist[:, native]
    out = {
        "depth": d,
        "minimum_hamming_histogram": np.bincount(minimum).tolist(),
        "one_bit_squared_chord_gain": 4 / d if d else 0,
    }
    for radius in (0, 1):
        costs = (dist <= radius).sum(1)
        out[str(radius)] = {
            "nonempty": int(np.count_nonzero(costs)),
            "reference_visits": int(costs.sum()),
            "native_retained": int(np.sum(assigned.diagonal() <= radius)),
            "permuted_expected": float(np.sum(assigned <= radius) / len(query)),
        }
    return out


def rotation(plane, native):
    """Rotate the fitted plane after projection. Distances are Euclidean."""
    ref, query = plane[: -len(native)], plane[-len(native) :]
    r = np.array([[1.0, 1.0], [-1.0, 1.0]]) / np.sqrt(2)

    def distances(x, y):
        return (x * x).sum(1)[:, None] + (y * y).sum(1) - 2 * (x @ y.T)

    base = distances(query, ref)
    together = distances(query @ r, ref @ r)
    relative = distances(query, ref @ r)
    opposite = distances(query @ r.T, ref)
    error = max(abs(base - together).max(), abs(relative - opposite).max())
    if error > 1e-12:
        raise ArithmeticError("rotary identity")
    top = base.argmin(1)
    return {
        "max_squared_distance_error": float(error),
        "common_changes": int(np.sum(top != together.argmin(1))),
        "key_only_changes": int(np.sum(top != relative.argmin(1))),
        "same_as_native": int(np.sum(top == native)),
        "key_only_same_as_native": int(np.sum(relative.argmin(1) == native)),
    }


def replay(root):
    with np.load(root / "chart.npz", allow_pickle=False) as f:
        code, plane, native = f["code"], f["plane"], f["native"]
        v2 = float(f["variance"])
        if (
            code.shape != (9019,)
            or code.dtype != np.uint16
            or plane.shape != (9019, 2)
            or not np.isfinite(plane).all()
            or native.shape != (512,)
            or native.min() < 0
            or native.max() >= 8507
            or not 0 < v2 <= 1
        ):
            raise ValueError("bad chart")
        meta = json.loads(str(f["metadata"]))
    ref, q = code[: -len(native)], code[-len(native) :]
    nr, nq = counts(ref), counts(q)
    d = focus(nr)
    return {
        "metadata": meta,
        "reference_rows": len(ref),
        "query_rows": len(q),
        "reference_prefixes": nr,
        "query_prefixes": nq,
        "reference_focus": d,
        "query_focus_diagnostic": focus(nq),
        "two_pc_share": v2,
        "curve_gate": v2 >= 0.40,
        "focused": gallery(ref, q, native, d),
        "full": gallery(ref, q, native, DEPTH),
        "rotation": rotation(plane, native),
    }


def report(ref55, ref56, root):
    from q53_data import load, sha
    from q54_decoder import unit
    from q56_fit import D, matrices
    from q57_cache import stream

    fit = load(D / "fit.json")
    ref, _, _, start, batches = matrices(ref55, ref56)
    if (
        batches != fit["batches"]
        or start != fit["historical"]
        or len(ref) != start + fit["matched"]
    ):
        raise ValueError("Q56 references")
    source, metadata = stream(root, "source")
    if len(source) != 512 or set(source) != {
        r["text"] for r in load(root / "panel.json")
    }:
        raise ValueError("unexpected inputs")
    if (root / "lists.json").exists() and metadata != load(root / "lists.json")[
        "source"
    ]:
        raise ValueError("changed embeddings")
    data = frame(ref, unit(np.stack(list(source.values()))))
    data["metadata"] = json.dumps(
        {
            "fit_sha256": sha(D / "fit.json"),
            "texts_sha256": hashlib.sha256("\n".join(source).encode()).hexdigest(),
            "source": metadata,
        },
        sort_keys=True,
    )
    np.savez_compressed(root / "chart.npz", **data)
    return replay(root)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 1:
        print(json.dumps(replay(args[0]), indent=2, sort_keys=True, allow_nan=False))
    else:
        result = report(*args)
        (args[-1] / "chart.json").write_text(
            json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
        )
