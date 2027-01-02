"""Check the lens and seven-step field directly in 1,024 dimensions.

Run python tools/rbf-field/nexus_projection.py nx work56/ssm-q56 after join.
Requires the original local batches and direction.npz. Writes aggregates only.
The direct path uses explicit stereographic coordinates and Euclidean distances.
Only the comparison path uses the compact Gram implementation.
"""

import hashlib
import json
import re
import sys
from pathlib import Path

import nexus_field as field
import numpy as np
from nexus_direct import orientations


def batches(root, files):
    vectors = {}
    for stem, seals in files.items():
        names, raw = (root / (stem + suffix) for suffix in (".json", ".f32"))
        if [field.digest(names), field.digest(raw)] != seals:
            raise ValueError(f"changed batch {stem}")
        texts = field.load(names)
        x = np.fromfile(raw, "<f4").reshape(len(texts), 1024).astype(float)
        norm = np.linalg.norm(x, axis=1, keepdims=True)
        if not np.isfinite(norm).all() or not np.all(norm > 0):
            raise ValueError("invalid embedding")
        vectors.update(zip(texts, x / norm, strict=True))
    return vectors


def reconstruct(root, weights):
    lists = field.load(root / "lists.json")
    rank = field.load(root / "rank.json")
    archive = weights / "direction.npz"
    if (
        lists["weights"] != field.digest(archive)
        or lists["proposals"] != field.digest(root / "proposals.json")
        or rank["lists"] != field.digest(root / "lists.json")
        or field.load(root / "capture.json")["rank"] != field.digest(root / "rank.json")
        or field.load(root / "panel-audit.json")["sha256"]
        != field.digest(root / "panel.json")
    ):
        raise ValueError("changed inputs")
    with np.load(archive, allow_pickle=False) as data:
        pole = data["mean"].astype(float).reshape(1024)
        pole /= np.linalg.norm(pole)
    source = batches(root, lists["source"])
    bank = batches(root, {**rank["feedback"], **rank["mirrors"]})
    panel = {
        hashlib.sha256(r["text"].encode()).hexdigest(): r
        for r in field.load(root / "panel.json")
    }
    groups = field.load(root / "proposals.json")
    obs = field.load(root / "observations.json")
    if sorted(o["key"] for o in obs) != sorted(panel) or len(obs) != 352:
        raise ValueError("incomplete capture")
    samples, target, panels = [], [], []
    for i, (o, row) in enumerate(zip(obs, field.load(root / "rows.json"), strict=True)):
        record = panel[o["key"]]
        gold = record["gold"]
        opts = groups[o["key"]]["options"]
        if o["gram"] != i or orientations(opts) != ([0, 1, 2, 3, 4, 6, 7, 8], 5):
            raise ValueError("list orientation mismatch")
        frame = opts[0]["frame"]
        a, b = frame["actor"], frame["recipient"]
        swap = {a: b, b: a}
        same = [j for j, q in enumerate(opts) if q["frame"] == frame]
        if same != [0, 1, 2, 3, 4, 8]:
            raise ValueError("changed matched forms")
        left = [opts[j]["text"] for j in same]
        right = [
            re.sub(
                r"\b[A-Za-z]+\b", lambda m, lookup=swap: lookup.get(m[0], m[0]), text
            )
            for text in left
        ]
        if right[0] != opts[5]["text"]:
            raise ValueError("unmatched swap")
        names = [q["text"] for q in opts] + right[1:]
        samples.append([source[record["text"]]] + [bank[t] for t in names])
        if (
            any(
                record[key] != row[key]
                for key in ("id", "panel", "group", "order", "voice")
            )
            or not row["valid"]
            or {a, b} != {gold["actor"], gold["recipient"]}
            or row["truth"] != (gold["actor"] < gold["recipient"])
            or row["correct_frames"]
            != [j for j, q in enumerate(opts) if q["frame"] == gold]
        ):
            raise ValueError("scoring join mismatch")
        for tag, j in o["choices"].items():
            f = opts[j]["frame"]
            if row["novoice" if tag == "no_voice" else tag] != (
                f["actor"] < f["recipient"]
            ):
                raise ValueError("output bit mismatch")
        target.append(1 if gold["actor"] == b else -1)
        panels.append(record["panel"])
    return np.asarray(samples), pole, np.asarray(target), np.asarray(panels)


def project(x, pole, power):
    h = (x @ pole)[:, :, None]
    v = ((x - h * pole) / (1 + h)) * power
    n2 = np.sum(v * v, axis=-1, keepdims=True)
    return (2 * v + (1 - n2) * pole) / (1 + n2)


def median_chord2(x):
    i, j = np.triu_indices(9, 1)
    return np.median(((x[:, i + 1] - x[:, j + 1]) ** 2).sum(-1), axis=1)


def direct(x, split, balanced, multiplier):
    left, right = split
    refs = x[:, left + right]
    state = x[:, 0].copy()
    prior = np.ones(len(left) + len(right))
    if balanced:
        prior[: len(left)] /= len(left)
        prior[len(left) :] /= len(right)
    for step in range(8):
        z = (
            -0.5
            * multiplier[:, None]
            * (2**step)
            * np.sum((refs - state[:, None]) ** 2, axis=-1)
        )
        p = np.exp(z - z.max(1, keepdims=True)) * prior
        p /= p.sum(1, keepdims=True)
        if step < 7:
            state = 0.5 * (state + np.einsum("bi,bik->bk", p, refs))
    return p[:, len(left) :].sum(1)


def verify(root, weights):
    gram = field.read(root)
    x, pole, target, panels = reconstruct(root, weights)
    out = {
        "rows": len(x),
        "steps": 7,
        "max_gram_error": 0.0,
        "max_mass_error": 0.0,
        "comparisons": 0,
        "sign_mismatches": 0,
        "min_gap": 1.0,
        "powers": {},
    }
    # Derive these independently of the compact path's index constants.
    original = ([1, 2, 3, 4, 5, 7, 8, 9], [6])
    matched = ([1, 2, 3, 4, 5, 9], [6, 10, 11, 12, 13, 14])
    pair = ([1], [6])
    baseline = median_chord2(x)
    for power in (0.5, 1, 2, 4):
        y = project(x, pole, power)
        g = field.lens(gram, power)
        out["max_gram_error"] = max(
            out["max_gram_error"], float(abs(g - y @ y.transpose(0, 2, 1)).max())
        )
        results = out["powers"][str(power)] = {}
        for mode in ("raw", "matched"):
            mult = ref = np.ones(len(x))
            if mode == "matched":
                mult = baseline / median_chord2(y)
                ref = field.scale(gram) / field.scale(g)
            arms = results[mode] = {}
            for tag, split, expected_split, bal in (
                ("direction", original, field.ORIGINAL, True),
                ("caption", original, field.ORIGINAL, False),
                ("symmetric", matched, field.BOTH, True),
                ("pair", pair, field.PAIR, True),
            ):
                prob = direct(y, split, bal, mult)
                signs = np.where(abs(prob - 0.5) <= 1e-10, 0, np.sign(prob - 0.5))
                check = field.path(g, expected_split, bal, multiplier=ref)
                error = abs(prob - check["p"])
                if not np.isfinite(error).all():
                    raise ValueError("nonfinite comparison")
                out["comparisons"] += len(prob)
                out["sign_mismatches"] += int(np.sum(signs != check["sign"]))
                out["max_mass_error"] = max(out["max_mass_error"], float(error.max()))
                out["min_gap"] = min(out["min_gap"], float(abs(prob - 0.5).min()))
                arms[tag] = {
                    name: {
                        "reverse": int(np.sum(signs[mask] == 1)),
                        "correct": int(np.sum(signs[mask] == target[mask])),
                    }
                    for name in ("primary", "factor")
                    if (mask := panels == name).any()
                }
    if (
        out["max_gram_error"] > 1e-11
        or out["max_mass_error"] > 1e-10
        or out["sign_mismatches"]
    ):
        raise ArithmeticError("projection disagreement")
    return out


if __name__ == "__main__":
    root, weights = map(Path, sys.argv[1:])
    (root / "projection.json").write_text(
        json.dumps(
            verify(root, weights),
            sort_keys=True,
            allow_nan=False,
            separators=(",", ":"),
        )
        + "\n"
    )
