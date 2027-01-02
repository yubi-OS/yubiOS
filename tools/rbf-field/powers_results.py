"""Join outcomes only after the blind choices and both return paths are sealed."""

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from nexus_field import digest, digest_text, load
from powers_panel import SEED, check
from powers_phase import report as phase
from powers_read import ARMS, EPS, readout
from q55b_generate import parse


def direction(frame):
    return 1 if frame["actor"] < frame["recipient"] else -1


def verify(root):
    for name, tag, source in (
        ("audit", "sha256", "panel"),
        ("rank", "lists", "lists"),
        ("capture", "rank", "rank"),
        ("cycle-lock", "capture", "capture"),
        ("cycle-lock", "rank", "rank"),
        ("cycle-lock", "selected", "selected"),
        ("delivery-lock", "cycle", "cycle-lock"),
        ("delivery-lock", "received", "received"),
    ):
        if load(root / (name + ".json"))[tag] != digest(root / (source + ".json")):
            raise ValueError(source + " drift")


def compare(hit, base, groups):
    labels, idx = np.unique(groups, return_inverse=True)
    if len(labels) != 64 or not np.all(np.bincount(idx) == 8):
        raise ValueError("cluster alignment")
    delta = np.bincount(idx, weights=hit.astype(int) - base.astype(int))
    draws = np.random.default_rng(SEED).integers(64, size=(10000, 64))
    ci = np.quantile(delta[draws].sum(1) / len(hit), [0.025, 0.975])
    return {
        "correct": int(hit.sum()),
        "repairs": int((hit & ~base).sum()),
        "harms": int((base & ~hit).sum()),
        "delta": float(hit.mean() - base.mean()),
        "interval": ci.tolist(),
        "complete_blocks": int((np.bincount(idx, weights=hit) == 8).sum()),
    }


def evaluate(root):
    verify(root)
    obs, indices, gaps, residual = readout(root)
    rows = load(root / "panel.json")
    check(rows)
    where = {o["key"]: i for i, o in enumerate(obs)}
    selected, received = load(root / "selected.json"), load(root / "received.json")
    if (
        len(where) != len(obs)
        or set(selected) != set(where)
        or set(where) != {digest_text(r["text"]) for r in rows}
    ):
        raise ValueError("unequal universes")
    hits = {k: [] for k in indices}
    records = []
    delivery = {k: Counter() for k in ARMS}
    participants = available = 0
    for r in rows:
        k = digest_text(r["text"])
        i = where[k]
        o = obs[i]
        g = r["gold"]
        first, reverse, verb, negative = o["frames"]
        if (
            reverse != dict(first, actor=first["recipient"], recipient=first["actor"])
            or negative != dict(first, negative=not first["negative"])
            or verb == first
            or dict(verb, verb=first["verb"]) != first
        ):
            raise ValueError("bad list")
        opts = [first] * 5 + [reverse, verb, negative, first]
        names = {g["actor"], g["recipient"]}
        valid = names == {first["actor"], first["recipient"]}
        participants += valid
        available += g in opts
        signals = {
            name: float(direction(first) * gaps[name][i]) if valid else 0.0
            for name in ("q56", "pair", "matched")
        }
        for name, choices in indices.items():
            f = opts[choices[i]]
            hit = f["actor"] == g["actor"] and f["recipient"] == g["recipient"]
            hits[name].append((hit, f == g))
            if name not in ARMS:
                continue
            caption = selected[k][name]
            if parse(caption) != f:
                raise ValueError("unsealed winner")
            out = received[caption]
            back = parse(out["text"])
            if back is None:
                raise ValueError("unsupported return")
            role_ok = (
                back["actor"] == g["actor"] and back["recipient"] == g["recipient"]
            )
            delivery[name].update(
                n=1,
                role=role_ok,
                fact=back == g,
                same_text=caption == out["text"],
                same_fact=f == back,
                persistent_wrong=f == back and f != g,
                repair=back == g and f != g,
                harm=back != g and f == g,
            )
            if name == "q56":
                signals["returned"] = (
                    direction(back) * out["gap"]
                    if {back["actor"], back["recipient"]} == names
                    else 0.0
                )
        records.append(
            {
                **{h: r[h] for h in ("id", "group", "role", "voice", "position")},
                "signals": signals,
            }
        )
    groups = [r["group"] for r in rows]
    scores = {}
    for name, results in hits.items():
        scores[name] = {"ties": int((abs(gaps[name]) <= EPS).sum())}
        for j, metric in enumerate(("role", "fact")):
            hit, base = (np.array(x)[:, j] for x in (results, hits["q56"]))
            s = compare(hit, base, groups)
            cube = hit.reshape(64, 2, 2, 2)
            s.update(
                both_roles=int(cube.all(1).sum()),
                by_voice_and_position=cube.sum((0, 1)).tolist(),
            )
            scores[name][metric] = s
    output = {
        "n": len(rows),
        "participants": participants,
        "available": available,
        "arms": scores,
        "primary_pass": all(
            scores["matched"][metric]["interval"][0] > 0 for metric in ("role", "fact")
        ),
        "return": delivery,
        "ratio_residuals": residual,
        "phase": phase(records),
    }
    return output, records


def write(root):
    result, records = evaluate(root)
    for name, value in (("results", result), ("signals", records)):
        (root / (name + ".json")).write_text(
            json.dumps(value, allow_nan=False, indent=2, sort_keys=True) + "\n"
        )


if __name__ == "__main__":
    write(Path(sys.argv[1]))
