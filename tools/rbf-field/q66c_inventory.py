"""Q66c inventory gate. One query supplies every score before candidate purchase.

Fit with Q66b and Q66c *pilot* streams only. "inventory" is the frozen rule.
Thresholds reflect development choices, without any safety guarantee.
"""

import argparse
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55b_generate import Generator
from q66_switch import matrix
from q66c_unknown import COLUMNS, ROOT, SEAL, B, accept, check, support

MODEL = ROOT / "trial" / "inventory-model.json"
PILOT = ("no_filter", "pair_99", "joint_99", "gaps_90")
RULES = (*PILOT, "predicate_only", "inventory")
FIELDS = [*COLUMNS, "unknown_verb"]
LOCK = "3ad96a5cb80215c1abcfd48f27bb19eee8586ff80b11884b6c074b4102c5cf83"
RIDGE = 0.1
LIMIT = 0.25


def training_seals():
    return {
        str(file.relative_to(B.parent)): sha(file)
        for file in [
            B / "numerical.sha256",
            ROOT / "numerical.sha256",
            B / "kit.sha256",
            B / "panel-open.json",
            ROOT / "labels.json",
            ROOT / "unknown.json",
        ]
    }


def fit(b, c):
    """The target is whether the predicate is absent from the six-verb inventory."""
    xs, groups = [], []
    for folder, receipt, stem, size in (
        (b, B, "train", 1536),
        (b, B, "trial", 3072),
        (b, B, "open", 128),
        (c, ROOT, "queries", 640),
    ):
        check(
            folder,
            [stem + suffix for suffix in (".f32", ".json")],
            receipt / "numerical.sha256",
        )
        xs.append(matrix(folder / (stem + ".f32"), size))
        if stem == "open":
            rows = load(B / "panel-open.json")["cases"]
            if [r["text"] for r in rows] != load(b / "open.json"):
                raise ValueError("open order")
            groups.append([r["regime"] for r in rows])
        elif stem == "queries":
            groups.append([r["kind"] for r in load(ROOT / "labels.json")])
        else:
            groups.append(["known"] * size)

    y = np.array([k in ("verbs", "both") for labels in groups for k in labels], float)
    x = unit(np.vstack(xs))
    if len(x) != len(y) or y.sum() != 128:
        raise ValueError("training classes")
    center, mean = x.mean(axis=0), y.mean()
    x -= center
    w = np.linalg.solve(x.T @ x + RIDGE * np.eye(1024), x.T @ (y - mean))
    return {
        "sources": training_seals(),
        "training": {"n": len(y), "unknown_verb": int(y.sum())},
        "penalty": RIDGE,
        "cutoff": LIMIT,
        "weights": w.round(10).tolist(),
        "intercept": float((mean - center @ w).round(10)),
    }


def model():
    m = load(MODEL)
    if (
        sha(MODEL) != LOCK
        or m["sources"] != training_seals()
        or m["cutoff"] != LIMIT
        or m["penalty"] != RIDGE
        or sha(ROOT / "unknown.json") != SEAL
        or len(m["weights"]) != 1024
        or not np.isfinite(m["weights"] + [m["intercept"]]).all()
    ):
        raise ValueError("inventory model or source drift")
    return m


def _decisions(rows):
    controls = load(ROOT / "unknown.json")["rules"]
    a = np.asarray(rows, dtype=float)
    if (
        a.ndim != 2
        or not len(a)
        or a.shape[1] != len(FIELDS)
        or not np.isfinite(a).all()
        or not np.isin(a[:, 0], [0, 1]).all()
    ):
        raise ValueError("invalid inventory rows")
    passes = {rule: [] for rule in RULES}
    for row in a:
        for rule in PILOT:
            passes[rule].append(int(accept(row, controls[rule]["thresholds"])))
        familiar = row[-1] < LIMIT
        passes["predicate_only"].append(int(row[0] and familiar))
        passes["inventory"].append(int(passes["pair_99"][-1] and familiar))
    return passes


def evidence(weights, x):
    """Record gated decisions and public scalar features only, preserving row order."""
    m = model()
    check(weights, ["event.npz", "roles.npz"], B / "kit.sha256")
    gen = Generator(weights)
    w = np.asarray(m["weights"])
    if np.ndim(x) != 2:
        raise ValueError("expected a query matrix")
    rows = [
        support(gen, raw) + [float(z @ w + m["intercept"])]
        for raw, z in zip(x, unit(x), strict=True)
    ]
    return {
        "model": sha(MODEL),
        "columns": FIELDS,
        "rows": rows,
        "passes": _decisions(rows),
    }


def recount(record):
    """Recompute all passes from the recorded scalar features with frozen cutoffs."""
    model()
    if record["model"] != sha(MODEL) or record["columns"] != FIELDS:
        raise ValueError("inventory receipt mismatch")
    result = _decisions(record["rows"])
    if result != record["passes"]:
        raise ValueError("inventory decisions differ")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("q66b", type=Path)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    fitted = fit(args.q66b, args.pilot)
    if args.write and not MODEL.exists():
        save(MODEL, fitted)
    if fitted != model():
        raise ValueError("refitted inventory differs")
    print(fitted["training"], sha(MODEL))
