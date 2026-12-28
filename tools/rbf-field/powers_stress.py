"""Exploratory sensitivity to the actual workbook rows. No estimate of a prior."""

import json
import sys
from pathlib import Path

import numpy as np
from nexus_field import ORIGINAL, digest_text, load, num, path, read, sign
from powers_workbook import BOOK, sheets_from


def run(gram, a, b):
    """A is mass per initial-direction caption, B mass on the lone reverse."""
    i = ORIGINAL[0] + ORIGINAL[1]
    gram = gram[:, :10, :10]
    g = gram[:, i, :][:, :, i]
    z = gram[:, 0, i].copy()
    prior = np.log(np.array([a] * 8 + [b]))

    def weights(u):
        scores = u + prior
        v = np.exp(scores - scores.max(1, keepdims=True))
        return v / v.sum(1, keepdims=True)

    static = weights(z * 128)[:, -1]
    w = weights(z)
    for h in np.diff(np.exp2(np.arange(15) / 2)):
        z += h * np.einsum("bij,bj->bi", g, w)
        w = weights(z)
    return np.stack([static, w[:, -1]])


def report(root, old):
    gram = np.concatenate([read(d) for d in [root, old]])
    sizes = [512, 96, 256]
    target = []
    panel = []
    for folder in (root, old):
        idx = {digest_text(r["text"]): r for r in load(folder / "panel.json")}
        for o in load(folder / "observations.json"):
            r = idx[o["key"]]
            a = o["frames"][0]
            b = r["gold"]
            if {a["actor"], a["recipient"]} != {b["actor"], b["recipient"]}:
                raise ValueError("participant mismatch")
            target.append(1 if a["actor"] != b["actor"] else -1)
            panel.append(r.get("panel", "fresh"))
    target = np.array(target)
    masks = {k: np.array(panel) == k for k in ("fresh", "primary", "factor")}
    if list(map(num, masks.values())) != sizes:
        raise ValueError("coverage")

    def stats(y):
        return {
            k: {
                name: {
                    "reverse": num(sign(v[m]) > 0),
                    "correct": num(sign(v[m]) == target[m]),
                    "ties": num(sign(v[m]) == 0),
                }
                for name, v in zip(("static", "moving"), y, strict=True)
            }
            for k, m in masks.items()
        }

    for factor in (1, 8):
        check = path(gram, balanced=factor == 8, steps=14)
        if not np.allclose(
            run(gram, 1, factor),
            np.stack([check["raw"], check["p"]]),
            atol=1e-11,
            rtol=0,
        ):
            raise ArithmeticError("Nexus control")
    results = {}
    worst = 0.0
    for sheet, (values, _, _) in sheets_from(BOOK).items():
        for number, r in enumerate(values, 2):
            a, b, f = map(float, (r["A"], r["B"], r["F"]))
            actual = run(gram, a, b)
            scaled = run(gram, 1, f)
            worst = max(worst, float(np.max(abs(actual - scaled))))
            if not np.array_equal(sign(actual), sign(scaled)):
                raise ValueError("common scale changed sign")
            results[f"{sheet}!{number}"] = {
                "B/A": str(r["F"]),
                "outcomes": stats(actual),
            }
    if worst > 1e-10:
        raise ArithmeticError("prior rescaling")
    ladder = {str(j): stats(run(gram, 1, 2 ** (j / 2))) for j in range(7)}
    return {
        "rows": results,
        "max_rescaling_error": worst,
        "lists": len(gram),
        "half_steps": ladder,
    }


if __name__ == "__main__":
    p = Path(sys.argv[1])
    out = report(p, Path(sys.argv[2]))
    (p / "stress.json").write_text(
        json.dumps(out, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"
    )
