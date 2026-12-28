"""Exploratory checks after the registered Nexus endpoints. No model selection."""

import json
import sys
from pathlib import Path

import numpy as np
from nexus_agreement import TRIPLES, score_triple
from nexus_field import (
    BOTH,
    ORIGINAL,
    PAIR,
    bootstrap,
    lens,
    load,
    num,
    path,
    rate,
    read,
    repairs,
    scale,
    sign,
)


def residuals(g, align):
    """Keep source, singleton and all their inner products fixed.

    Orthogonalize or align only the leftover components on the eight-key side.
    Work on the 10x10 source + original list, with no unmodified extra keys.
    """
    a = ORIGINAL[0]
    out = g[:, :10, :10].copy()
    u = out[:, a, 0]
    w = out[:, 6, 0:1]
    if np.any(abs(w) >= 1 - 1e-12):
        raise ValueError("collinear anchors")
    v = (out[:, a, 6] - w * u) / np.sqrt(1 - w * w)
    r = np.sqrt(np.maximum(0, 1 - u * u - v * v))

    def outer(x):
        return x[:, :, None] * x[:, None, :]

    part = outer(r)
    if not align:
        part *= np.eye(len(a))
    out[:, np.array(a)[:, None], a] = outer(u) + outer(v) + part
    if (
        np.linalg.eigvalsh(out).min() < -1e-10
        or np.max(abs(np.diagonal(out, axis1=1, axis2=2) - 1)) > 1e-10
    ):
        raise ArithmeticError("invalid alternative")
    return out


def counterfactual(g, target):
    a = ORIGINAL[0]
    rho = np.sqrt(g[:, a, :][:, :, a].mean((1, 2)))
    results = {}
    for name, matrix in [
        ("original", g),
        ("orthogonal", residuals(g, False)),
        ("aligned", residuals(g, True)),
    ]:
        new = np.sqrt(matrix[:, a, :][:, :, a].mean((1, 2)))
        entry = {
            "mean_rho": rate(new),
            "lower": num(new < rho - 1e-12),
            "higher": num(new > rho + 1e-12),
        }
        for label, bal in (("direction", True), ("caption", False)):
            r = path(matrix, balanced=bal)
            entry[label] = {
                "initial_reverse": num(sign(r["initial"]) == 1),
                "reverse": num(r["sign"] == 1),
                "correct": num(r["sign"] == target),
                "static_correct": num(sign(r["raw"]) == target),
                "mean_reverse_mass": rate(r["p"]),
                "steps_growing": num(r["growth"] > 1e-12),
                "spread": rate(r["spread"]),
            }
        results[name] = entry
    return results


def covariance(rows):
    readers = TRIPLES["base"]
    e = np.array([[r[k] - r["truth"] for k in readers] for r in rows], float)
    labels = [(r["truth"], r["order"], r["voice"]) for r in rows]
    for cell in set(labels):
        which = np.array([l == cell for l in labels])
        e[which] -= e[which].mean(0)
    cov = e.T @ e / len(e)
    cross = cov[np.triu_indices(3, 1)]
    return {
        "readers": list(readers),
        "matrix": cov.tolist(),
        "shares": (cross / cross.sum()).tolist() if cross.sum() else None,
    }


def check(gram, rows):
    if not all(r["valid"] for r in rows):
        raise ValueError("requires complete matched panels")
    g = lens(gram, 1.0)
    target = np.array([1 if r["first"] != r["truth"] else -1 for r in rows])
    groups = np.array([r["group"] for r in rows])
    out = {
        "concentration": counterfactual(g, target),
        "covariance": covariance(rows),
        "lenses": {},
    }
    for power in (0.5, 1.0, 2.0, 4.0):
        h = lens(gram, power)
        entry = {}
        for name, split in [("pair", PAIR), ("symmetric", BOTH)]:
            r = path(g, split)
            base = r["sign"] == target
            now = path(h, split)
            for mode, pred in [
                ("raw", now["sign"]),
                ("matched", path(h, split, multiplier=scale(g) / scale(h))["sign"]),
                ("static", sign(now["raw"])),
            ]:
                hit = pred == target
                benchmark = base if mode != "static" else sign(r["raw"]) == target
                entry[name + "_" + mode] = dict(
                    **repairs(hit, benchmark),
                    ties=num(pred == 0),
                    interval=bootstrap(hit, benchmark, groups),
                )
            if name == "pair":
                if not np.all(now["sign"] == sign(now["raw"])) or np.any(
                    now["sign"] == 0
                ):
                    raise ArithmeticError("pair sign")
                changed = [
                    dict(row, pair=row["first"] ^ int(d == 1))
                    for row, d in zip(rows, now["sign"], strict=True)
                ]
                if power == 1.0 and changed != rows:
                    raise ValueError("pair disagreement")
                entry["vote"] = score_triple(changed, TRIPLES["matched"])
                cells = {}
                for row, base_hit, new_hit in zip(
                    rows, base, now["sign"] == target, strict=True
                ):
                    key = (row["voice"] or "prose") + "/" + row["order"]
                    cell = cells.setdefault(
                        key,
                        {
                            "n": 0,
                            "q56": 0,
                            "native": 0,
                            "lens": 0,
                            "repairs": 0,
                            "harms": 0,
                        },
                    )
                    cell["n"] += 1
                    cell["q56"] += int(row["truth"] == row["q56"])
                    cell["native"] += int(base_hit)
                    cell["lens"] += int(new_hit)
                    cell["repairs"] += int(new_hit and not base_hit)
                    cell["harms"] += int(base_hit and not new_hit)
                entry["pair_by_form"] = cells
        out["lenses"][str(power)] = entry
    return out


def run(root):
    g = read(root)
    rows = load(root / "rows.json")
    obs = load(root / "observations.json")
    out = {}
    for wave in ("primary", "factor"):
        which = [i for i, r in enumerate(rows) if r["panel"] == wave]
        out[wave] = check(g[[obs[i]["gram"] for i in which]], [rows[i] for i in which])
    return out


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    (folder / "controls.json").write_text(
        json.dumps(run(folder), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
