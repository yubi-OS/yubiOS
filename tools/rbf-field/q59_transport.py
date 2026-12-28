"""Retrospective chart and signed grammar diagnostics on Q59. No refitting of readers."""

import sys
from pathlib import Path

import numpy as np
from nexus_field import lens
from powers_chart import counts, focus, frame, gallery, rotation
from powers_phase import signal
from q53_data import load
from q54_decoder import unit
from q55_freeze import digest
from q57_cache import stream
from q59_fusion import ROOT, development, scores
from q59_results import dump


def chart(folders, folder):
    def source(directory):
        src, meta = stream(directory, "source")
        if load(directory / "lists.json")["source"] != meta:
            raise ValueError("source mismatch")
        return unit(np.stack(list(src.values())))

    ref = np.vstack([source(p) for p in folders])
    query = source(folder)
    if len(ref) != 768 or len(query) != 256:
        raise ValueError("unexpected chart cohort")
    data = frame(ref, query)
    r, q = np.split(data["code"], [len(ref)])
    n = counts(r)
    d = focus(n)
    return {
        "ref": n,
        "query": counts(q),
        "depth": d,
        "variance": float(data["variance"]),
        "rotation": rotation(data["plane"], data["native"]),
        "visits": gallery(r, q, data["native"], d),
    }


def orientation(x):
    # Position is actor mention order, held fixed across the role swap.
    b = (x[:, 0] + x[:, 1]) / 2
    s = (x[:, 0] - x[:, 1]) / 2
    complete = s > np.abs(b)
    if not np.array_equal(complete, (x[:, 0] > 0) & (x[:, 1] < 0)):
        raise ArithmeticError("signed test")
    spectrum = signal(x[:, :, [0, 1, 3, 2]])
    return {
        "nonpositive": int((s <= 0).sum()),
        "overwhelmed": int(((s > 0) & ~complete).sum()),
        "both": int(complete.sum()),
        "aligned": spectrum["truth_cosine"],
        "role_energy": spectrum["position"]["c8_odd_share"],
        "pure_role": spectrum["position"]["walsh_share"]["role"],
        "alternating_hits": spectrum["alternating_flip_hits"],
        "power_error": spectrum["alternating_flip_power_error"],
    }


def ratio(g):
    # Square of d(x,a) d(b,c) / (d(x,b) d(a,c)).
    def value(z):
        u = 1 - z
        return u[:, 0, 1] * u[:, 6, 2] / (u[:, 0, 6] * u[:, 1, 2])

    base = value(g)
    if not np.isfinite(base).all() or np.any(base <= 0):
        raise ValueError("degenerate quadruple")
    return max(float(abs(value(lens(g, t)) / base - 1).max()) for t in (0.5, 1, 2, 4))


def report(folders, folder):
    gaps, obs, g = scores(development(folders), folder)
    panel = load(folder / "panel.json")
    ix = {o["key"]: i for i, o in enumerate(obs)}
    order = [ix[digest(r["text"])] for r in panel]
    a = np.array(
        [
            1 if f["actor"] < f["recipient"] else -1
            for f in (o["frames"][0] for o in obs)
        ]
    )
    return {
        "chart": chart(folders, folder),
        "max_ratio_error": ratio(g),
        "oriented": {
            k: orientation((a * m)[order].reshape(32, 2, 4)) for k, m in gaps.items()
        },
    }


if __name__ == "__main__":
    first, second, folder = map(Path, sys.argv[1:])
    dump(ROOT, "transport", report((first, second), folder))
