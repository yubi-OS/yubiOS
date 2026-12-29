"""Reconstruct the exploratory sender-rule comparisons on the first three kits.

Supply the extracted primary, confirmation and recovery kits in that order.
All 32 checks (including a repeated majority rule) used the same reports.
These comparisons describe selection on development data, not validation.
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import ssm_weights
from q53_data import load, save
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q56_select import WEIGHT
from q65_recount import FAMILIES, _paired
from q65_run import D_CONFIRM, D_RECOVERY, DEFAULT, Q65D
from q65c_reader import _margins
from q65d_dual_reader import Reader, release
from q65d_guard_audit import inputs, variants
from q65d_reader import Reader as Registered

BASES = ("stock", "q56", "refit")
MAIN = ("strict", "disagreement", "m+s")
TRIALS = (Q65D, D_CONFIRM, D_RECOVERY)


def rules(margins, qa, ra):
    """Conditions for *permitting* a release when wide references disagree."""
    m, s, o = margins
    total = m + s + o
    majority = sum(x < 0 for x in margins) >= 2
    return {
        "strict": False,
        "disagreement": True,
        "m": m < 0,
        "s": s < 0,
        "o": o < 0,
        "m+s+o": total < 0,
        "s+o": s + o < 0,
        "ra>qa": ra > qa,
        "2ra>qa": 2 * ra > qa,
        "majority": majority,
        "m|s": m < 0 or s < 0,
        "s|o": s < 0 or o < 0,
        "m|o": m < 0 or o < 0,
        "m<-0.1": m < -0.1,
        "m<0.1": m < 0.1,
        "m<0.25": m < 0.25,
        "m+(s+o)/2": m + 0.5 * (s + o) < 0,
        "m+s": release(margins),
        "m+o": m + o < 0,
        "1.5m+s+o": 1.5 * m + s + o < 0,
        "m+s/2+o": m + 0.5 * s + o < 0,
        "m+s+o/2": m + s + 0.5 * o < 0,
        "m+2s+o": m + 2 * s + o < 0,
        "m+s+2o": m + s + 2 * o < 0,
        "tanh_sum": sum(np.tanh(margins)) < 0,
        "majority_repeat": majority,
        "signed_sqrt_sum": sum(np.sign(margins) * np.sqrt(np.abs(margins))) < 0,
        "m+s+o+0.1": total + 0.1 < 0,
        "m+s+o-0.1": total - 0.1 < 0,
        "m+s+o-10ra": total - ra * 10 < 0,
        "m+s+o+10qa": total + qa * 10 < 0,
        "m+s+o+10(qa-ra)": total + (qa - ra) * 10 < 0,
    }


def gap(reader, row, frames, cos):
    """Absolute difference of the two best sender-specific Q56 scores."""
    _, base, cross = reader.evidence(row)
    scores = cos + WEIGHT / 2 * _margins(base + cross, frames)
    same = np.array([f["actor"] == frames[0]["actor"] for f in frames])
    return abs(scores[same].max() - scores[~same].max())


def reconstruct(reader, x, captions, vectors, picks, trial):
    frames = [parse(c) for c in captions]
    sealed = dict(zip(trial.arms, picks, strict=True))
    proposal = {
        "route": "event",
        "options": [
            {"frame": f, "text": c} for f, c in zip(frames, captions, strict=True)
        ],
    }
    width, ix, locked = list(variants(reader, x, frames, vectors))[-1]
    if width != 29 or ix["q56"] != sealed["q56"]:
        raise ValueError("matched Q56 drift")
    choices = dict.fromkeys(rules([0, 0, 0], 0, 0), ix["q65d"])
    if locked and frames[ix["q56"]]["actor"] != frames[sealed["refit"]]["actor"]:
        base = Registered.select(reader, x, proposal, vectors)
        cos = unit(vectors) @ unit(x)[0]
        gaps = [gap(r, x, frames, cos) for r in (reader, reader.refit)]
        for key, allow in rules(base["stock_margins"], *gaps).items():
            if allow:
                choices[key] = ix["unlocked"]
    original = "strict" if trial == Q65D else "disagreement"
    if (
        choices[original] != sealed["q65d"]
        or choices["m+s"] != reader.select(x, proposal, vectors)["index"]
    ):
        raise ValueError("sealed or dual reader drift")
    return {a: frames[sealed[a]] for a in BASES} | {
        k: frames[i] for k, i in choices.items()
    }


def summarize(records, competitive):
    def direction(f, gold):
        return int(
            f is not None
            and (f["actor"], f["recipient"]) == (gold["actor"], gold["recipient"])
        )

    results = {}
    for rule in rules([0, 0, 0], 0, 0):
        summary = {"exact": sum(p[rule] == gold for _, gold, p in records)}
        if competitive:
            lower = {}
            for a in BASES:
                paired = _paired(
                    [
                        (b, direction(p[a], g), direction(p[rule], g))
                        for b, g, p in records
                    ]
                )
                lower[a] = paired["interval"][0]
                summary["direction"] = paired["after"]
            summary["min_lower"] = min(lower.values())
            if rule in MAIN:
                summary["lower"] = lower
        results[rule] = summary
    return {
        "n": len(records),
        "missing": sum(p["stock"] is None for _, _, p in records),
        "rules": results,
    }


def panel(kit, trial, reader):
    rows, source, menus, captions, keys, picks = inputs(kit, trial)
    groups = {g: [] for g in (*FAMILIES, "clean", "single")}
    for r in rows:
        if r["type"] not in (*FAMILIES, "single"):
            continue
        group = "clean" if r.get("view") == "clean" else r["type"]
        text = r["text"]
        key = digest(text)
        indices = menus[key]
        if indices:
            choices = reconstruct(
                reader,
                source[text],
                [captions[i] for i in indices],
                keys[indices],
                picks[key],
                trial,
            )
        else:
            if picks[key]:
                raise ValueError("picks on empty route")
            choices = dict.fromkeys((*BASES, *rules([0, 0, 0], 0, 0)))
        groups[group].append((r.get("block"), r["facts"][0], choices))
    if len(groups["single"]) != 96 or len(groups["clean"]) != 512:
        raise ValueError("incomplete panel")
    return {g: summarize(rs, g in FAMILIES) for g, rs in groups.items()}


def audit(kits):
    with TemporaryDirectory() as tmp:
        weights = Path(tmp) / "weights"
        ssm_weights.install(weights, replay=True)
        reader = Reader(weights, DEFAULT.root / "q65.npz")
        tables = {
            k: panel(p, t, reader)
            for k, p, t in zip(
                ("primary", "confirmation", "recovery"), kits, TRIALS, strict=True
            )
        }
    floors = {
        rule: [
            t[f]["rules"][rule]["min_lower"] for t in tables.values() for f in FAMILIES
        ]
        for rule in rules([0, 0, 0], 0, 0)
    }
    return {
        "development_only": True,
        "direction_floor": -0.02,
        "worst_lower": {k: min(v) for k, v in floors.items()},
        "panels": tables,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=3, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit(args.private)
    if args.output:
        save(args.output, report)
    elif report != load(Q65D.root / "dual-audit.json"):
        raise ValueError("development audit drift")
    print({k: report["worst_lower"][k] for k in MAIN})
