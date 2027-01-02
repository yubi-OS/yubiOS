"""Additional Q64b attribution and audit of the fixed-background comparison."""

from collections import Counter

from q53_data import load, save
from q55_freeze import digest
from q64b_panel import PANELS
from q64b_run import frozen
from q64b_score import groups, paired, predictions, record

METHODS = ("q64", "originals", "augmented", "q64b")


def four_cells(group, selected):
    """Count only complete polarity squares, including absent routes as misses."""
    grid = {}
    for r in group:
        group_id = (r["block"], r["form"], r["flip"])
        key = (r["facts"][0]["negative"], r["view"])
        grid.setdefault(group_id, {})[key] = (
            r["facts"][0],
            selected[digest(r["text"])],
        )
    if len(grid) != 128 or any(len(x) != 4 for x in grid.values()):
        raise ValueError("incomplete sign contrast")
    out = {}
    for name in METHODS:
        hits = Counter()
        for square in grid.values():
            hits["n"] += 1
            hits["sign"] += all(
                f["negative"] == s.get(name, {}).get("negative")
                for f, s in square.values()
            )
            hits["exact"] += all(f == s.get(name) for f, s in square.values())
            for neg in (False, True):
                f, g = [square[neg, view][1].get(name) for view in ("cue", "neutral")]
                hits["comparable"] += bool(f and g)
                hits["flip"] += bool(f and g and f["negative"] != g["negative"])
        out[name] = hits
    return out


def analyze(folder):
    data, bank = record(folder)
    variants = frozen(folder, "controls")
    fixed = frozen(folder, "matched")
    audit = load(folder / "recount.json")
    if set(variants) != {digest(r["text"]) for r in data}:
        raise ValueError("incomplete controls")
    selected = {}
    for k, idx in variants.items():
        m = bank[k]
        frames = m["frames"]
        if not frames:
            if idx:
                raise ValueError("unexpected choice")
            selected[k] = {}
            continue
        if len(idx) != 2 or any(type(i) is not int or not 0 <= i < 29 for i in idx):
            raise ValueError("invalid polarity control")
        base = frames["q64"]
        one, two = [m["offered"][j] for j in idx]
        if any(dict(base, negative=f["negative"]) != f for f in (one, two)):
            raise ValueError("control changed a protected field")
        selected[k] = dict(zip(METHODS, (base, one, two, frames["q64b"]), strict=True))
    squares = {}
    summary = {}
    intervention = {}
    misses = {}
    for name, group in groups(data):
        if name in ("authored", "two", "dual", "guard", "empty"):
            continue
        c = {a: Counter() for a in METHODS}
        lost = []
        for r in group:
            k = digest(r["text"])
            target = r["facts"][0]
            fg = selected[k].get("q64", {})
            for a in METHODS:
                f = selected[k].get(a, {})
                good = f.get("negative") == target["negative"]
                sign = "denied" if target["negative"] else "affirmative"
                c[a].update(
                    n=1,
                    exact=int(f == target),
                    polarity=int(good),
                    gains=int(f == target and fg != target),
                    losses=int(f != target and fg == target),
                )
                c[a][sign + "_n"] += 1
                c[a][sign] += int(good)
            if name == "single":
                old = selected[k].get("q64b", {})
                direct = predictions(r, bank, "direct")
                bound = predictions(r, bank, "bound")
                if old != target or bound != [target]:
                    lost.append(
                        {
                            "id": r["id"],
                            "vector_errors": [
                                key for key in target if target[key] != old.get(key)
                            ],
                            "direct": direct,
                            "bound": bound,
                        }
                    )
        if lost:
            misses[name] = lost
        summary[name] = c
        if name not in PANELS:
            continue
        squares[name] = four_cells(group, selected)
        intervention[name] = {}
        for sign in ("affirmative", "denied"):
            cue = [
                r
                for r in group
                if r["view"] == "cue"
                and r["facts"][0]["negative"] == (sign == "denied")
            ]

            def correct(r, alternate):
                k = digest(r["text"])
                if not bank[k]["offered"]:
                    return 0
                f = (
                    bank[k]["offered"][fixed[k]]
                    if alternate
                    else bank[k]["frames"]["q64"]
                )
                return int(f["negative"] == r["facts"][0]["negative"])

            test = paired(cue, lambda r: correct(r, False), lambda r: correct(r, True))
            check = audit["matched"][name][sign]["negative"]
            if any(
                test[k] != check[k]
                for k in ("gain", "interval", "two_sided", "repairs", "losses")
            ):
                raise ValueError("fixed menu audit")
            intervention[name][sign] = test
    result = {
        "four_cells": squares,
        "sign": summary,
        "fixed": intervention,
        "errors": misses,
    }
    save(folder / "analysis.json", result)
    return result
