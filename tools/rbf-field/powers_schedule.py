"""Revisit the frozen Nexus panels with another precision grid and a lens invariant.

The coefficient vector represents s*y, the unnormalized state in the basis
of the original source followed by this arm's keys. No labels enter dynamics.
"""

import json
import sys
from pathlib import Path

import nexus_field as field
import numpy as np

ARMS = {
    "caption": (field.ORIGINAL, False),
    "direction": (field.ORIGINAL, True),
    "pair": (field.PAIR, True),
    "symmetric": (field.BOTH, True),
}


def grids():
    return {
        "7": np.diff(np.exp2(np.arange(8))),
        "14": np.diff(np.exp2(np.arange(15) / 2)),
        "28": np.diff(np.exp2(np.arange(29) / 4)),
        "14_reversed": np.diff(np.exp2(np.arange(15) / 2))[::-1],
    }


def ledger(h):
    s = np.r_[1.0, 1.0 + np.cumsum(h)]
    return {
        "precision": s.tolist(),
        "increments": h.tolist(),
        "increment_sum": float(sum(h)),
        "sample_sum": float(sum(s)),
        "source_weight": float(1 / s[-1]),
        "mean_weights": (h / s[-1]).tolist(),
    }


def trajectory(gram, split, balanced, h):
    left, right = split
    idx = [0] + left + right
    g = gram[:, idx, :][:, :, idx[1:]]
    k = len(left)
    prior = np.zeros(len(idx) - 1)
    if balanced:
        prior[k:] = np.log(k / len(right))

    def measure(z):
        logits = z + prior
        odds = field.logsum(logits[:, k:]) - field.logsum(logits[:, :k])
        w = np.exp(logits - field.logsum(logits)[:, None])
        return odds, w, field.dot(w, np.einsum("bij,bj->bi", g[:, 1:], w))

    state = np.zeros((len(g), len(idx)))
    state[:, 0] = 1
    start, w, norm = measure(g[:, 0])
    d = start
    growth, change = [], []
    for step in h:
        state[:, 1:] += step * w
        nxt, w, norm2 = measure(np.einsum("bi,bij->bj", state, g))
        growth.append(norm2 - norm)
        change.append(nxt - d)
        d, norm = nxt, norm2
    stop = 1 + sum(h)
    fixed, v, _ = measure(stop * g[:, 0])
    if (
        not np.allclose(state.sum(1), stop, atol=1e-10, rtol=0)
        or np.min(growth) < -1e-10
    ):
        raise ArithmeticError("precision conservation or mean growth")
    return {
        "p": w[:, k:].sum(1),
        "velocity": (d - start) / (stop - 1),
        "growth": np.array(growth).T,
        "changes": np.array(change).T,
        "static": {"p": v[:, k:].sum(1), "velocity": (fixed - start) / (stop - 1)},
    }


def describe(result, target, base):
    decision = field.sign(result["p"])
    hits = decision == target
    out = field.repairs(hits, field.sign(base) == target)
    out.update(
        reverse=field.num(decision > 0),
        ties=field.num(decision == 0),
        changed_vs_7=field.num(decision != field.sign(base)),
        mean_abs_mass_delta_vs_7=field.rate(abs(result["p"] - base)),
        mean_reverse_mass=field.rate(result["p"]),
        truth_velocity=field.rate(target * result["velocity"]),
    )
    if "growth" in result:
        rise = result["growth"] > 1e-12
        away = target[:, None] * result["changes"] < -1e-12
        out.update(
            steps=int(rise.size),
            growing=field.num(rise),
            growing_against_truth=field.num(rise & away),
        )
    return out


def cross_ratio(g):
    """d(x,A) d(B,C) / (d(x,B) d(A,C)), for C the second wording."""
    i, j = np.triu_indices(4, 1)
    idx = np.array([0, 1, 6, 2])
    d2 = 2 * (1 - g[:, idx[i], idx[j]])
    ok = d2.min(axis=1) > 1e-12
    ratio = np.sqrt(
        np.prod(d2[ok][:, [0, 5]], axis=1) / np.prod(d2[ok][:, [1, 4]], axis=1)
    )
    return ok, ratio


def lens_audit(gram, target):
    native = field.lens(gram, 1)
    valid, ref = cross_ratio(native)
    out = {}
    original = field.path(native, field.PAIR)["sign"]
    for power in (1, np.sqrt(2), 2):
        g = field.lens(gram, power)
        ok, current = cross_ratio(g)
        if not np.array_equal(ok, valid):
            raise ArithmeticError("degeneracy changed")
        err = float(np.max(abs(current / ref - 1))) if ok.any() else None
        if err is not None and err > 1e-9:
            raise ArithmeticError("chord cross ratio")
        decision = field.path(g, field.PAIR)["sign"]
        if not np.array_equal(decision, np.sign(g[:, 0, 6] - g[:, 0, 1])):
            raise ArithmeticError("ambiguous pair")
        out[str(power)] = {
            **field.repairs(decision == target, original == target),
            "changed_among_valid": field.num((decision != original) & ok),
            "valid": field.num(ok),
            "max_relative_error": err,
        }
    return out


def panel(gram, target):
    out = {"rows": len(target), "cross_ratios": lens_audit(gram, target)}
    native = field.lens(gram, 1)
    for tag, (split, balanced) in ARMS.items():
        arms = {
            key: trajectory(native, split, balanced, h) for key, h in grids().items()
        }
        base = arms["7"]["p"]
        arms["static"] = arms["7"]["static"]
        out[tag] = {key: describe(result, target, base) for key, result in arms.items()}
        forward, reverse = (arms[key]["p"] for key in ("14", "14_reversed"))
        out[tag]["14_reversed"]["vs_14"] = {
            **field.repairs(
                field.sign(reverse) == target, field.sign(forward) == target
            ),
            "changed": field.num(field.sign(reverse) != field.sign(forward)),
            "mean_abs_mass_delta": field.rate(abs(reverse - forward)),
        }
        for steps in (7, 14, 28):
            check = field.path(native, split, balanced, steps)
            result = arms[str(steps)]
            if any(
                not np.allclose(result[k], check[k], atol=1e-10, rtol=0)
                for k in ("p", "velocity", "growth", "changes")
            ) or not np.array_equal(field.sign(result["p"]), check["sign"]):
                raise ArithmeticError("independent grid replay")
    return out


def report(root):
    gram = field.read(root)
    obs = field.load(root / "observations.json")
    rows = field.load(root / "rows.json")
    labels = {field.digest_text(r["text"]): r for r in field.load(root / "panel.json")}
    for i, (o, r) in enumerate(zip(obs, rows, strict=True)):
        gold = labels[o["key"]]
        if (
            r["id"] != gold["id"]
            or r["panel"] != gold["panel"]
            or o["gram"] != i
            or not r["valid"]
            or r["truth"] != int(gold["gold"]["actor"] < gold["gold"]["recipient"])
            or r["first"] != int(o["frames"][0]["actor"] < o["frames"][0]["recipient"])
        ):
            raise ValueError("Nexus join")
    target = np.array([1 if r["first"] != r["truth"] else -1 for r in rows])
    output = {"grids": {name: ledger(h) for name, h in grids().items()}}
    for wave, count in (("primary", 96), ("factor", 256)):
        which = np.array([r["panel"] == wave for r in rows])
        if which.sum() != count:
            raise ValueError("coverage")
        output[wave] = panel(gram[which], target[which])
    return output


if __name__ == "__main__":
    print(
        json.dumps(report(Path(sys.argv[1])), indent=2, sort_keys=True, allow_nan=False)
    )
