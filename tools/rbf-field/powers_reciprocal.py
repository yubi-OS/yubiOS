"""Post hoc Q14–16 controls. Swap the axes separately from swapping the source roles."""

import json
from pathlib import Path

import numpy as np
from nexus_field import BOTH, digest_text, load, read
from powers_panel import check
from powers_read import EPS, readout
from powers_workbook import BOOK, sheets_from


def logmean(x, beta):
    if beta <= 0:
        raise ValueError("positive inverse temperature required")
    u = x.max(1)
    return u + np.log(np.exp(beta * (x - u[:, None])).mean(1)) / beta


def gap(a, b, beta):
    return logmean(a, beta) - logmean(b, beta)


def workbook():
    pairs = np.array(
        [
            [float(r["A"]), float(r["B"])]
            for rows, _, _ in sheets_from(BOOK).values()
            for r in rows
        ]
    )
    x, y = np.log2(pairs).T
    err = 0.0
    for k in range(15):
        for swap in (False, True):
            shifted = (pairs[:, ::-1] if swap else pairs) * np.exp2(k / 2)
            a, b = np.log2(shifted).T
            s, r = a + b, b - a
            err = max(
                err,
                float(abs(s - (x + y + k)).max()),
                float(abs(r - (x - y if swap else y - x)).max()),
            )
    if err > 1e-12:
        raise ArithmeticError("calibrated axes")
    return {
        "rows": len(x),
        "equal": int((x == y).sum()),
        "checks": 30 * len(x),
        "max_absolute_error_bits": err,
    }


def report(root):
    obs, idx, raw, _ = readout(root)
    gram = read(root)
    a, b = (gram[:, 0, cols] - 1 for cols in BOTH)
    frozen = idx["q56"] != 5
    # Every prediction is made on a single report. The grouped tests below
    # use sibling reports only for counting complete swaps.
    offsets = 2 * np.array([o["offset"] for o in obs])
    paths = [(k, gap(a, b, np.exp2(k / 2))) for k in range(15)]
    panel = load(root / "panel.json")
    check(panel)
    order = {o["key"]: j for j, o in enumerate(obs)}
    ix = np.array([order[digest_text(r["text"])] for r in panel])
    target = np.array(
        [
            obs[i]["frames"][0]["actor"] == r["gold"]["actor"]
            for i, r in zip(ix, panel, strict=True)
        ]
    )
    if len({(r["group"], r["position"], r["voice"]) for r in panel}) != 256:
        raise ValueError("grammar counts")
    results = []
    for k, margin in paths:
        row = {
            "half_steps": k,
            "beta": float(np.exp2(k / 2)),
            "swap_error": float(abs(margin + gap(b, a, np.exp2(k / 2))).max()),
            "max_vs_mean_log": float(abs(margin - raw["mean"]).max()),
        }
        for label, z, control in (
            ("plain", margin, "mean"),
            ("with_offset", margin + offsets, "matched"),
        ):
            tie = abs(z) <= EPS
            choose = np.where(tie, frozen, z > 0)
            hit = choose[ix] == target
            base = (idx[control][ix] != 5) == target
            row[label] = {
                "ties": int(tie.sum()),
                "roles": int(hit.sum()),
                "both": int(hit.reshape(64, 2, 2, 2).all(axis=1).sum()),
                "repairs_vs_mean_log": int((hit & ~base).sum()),
                "harms_vs_mean_log": int((base & ~hit).sum()),
            }
        results.append(row)
    return {"workbook": workbook(), "log_ratio_of_means": results}


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/powers"
    (root / "reciprocal.json").write_text(json.dumps(report(root), indent=2) + "\n")
