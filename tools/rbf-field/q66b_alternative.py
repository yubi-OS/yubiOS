"""One extra candidate on the exposed Q66 reports. Raw cosine, no fitted threshold."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55b_generate import parse, phrase
from q66_switch import archive, matrix
from q66b_probe import OLD


def alternate(s, count):
    frame = parse(s)
    if not frame or frame["count"] == count:
        raise ValueError("need a valid caption and a distinct runner-up")
    for style in ("active", "passive", "dative", "recipient"):
        for spell in (False, True):
            if s == phrase(frame, style, spell):
                edited = phrase(dict(frame, count=count), style, spell)
                if parse(edited) != dict(frame, count=count):
                    raise ValueError("ill-formed alternative")
                return edited
    raise ValueError("unknown caption")


def candidates(work):
    # Frozen generator and Q65e choices only. Keep every original report in the analysis.
    menus = load(OLD / "menu.json")
    selected = load(OLD / "picks.json")
    for key, (r, _) in load(work / "rankings.json")["archived"].items():
        i = int(key)
        s = menus[i][selected[i]["indices"]["q65e_29"]]
        if parse(s)["count"] != r[0][0]:
            raise ValueError("rank mismatch")
        yield i, s, alternate(s, r[0][1])


def run(work, original, primary, prepare):
    inputs = load(OLD / "receipts.json")["files"]
    for name in ("sources.f32", "needed.json", "needed.f32"):
        if sha(original / name) != inputs[name]:
            raise ValueError("Q66 input drift")
    bank = archive(primary)
    old = load(original / "needed.json")
    bank.update(zip(old, matrix(original / "needed.f32", len(old)), strict=True))
    trials = list(candidates(work))
    if len(trials) != 384 or any(a not in bank for i, a, b in trials):
        raise ValueError("incomplete originals")
    need = list(dict.fromkeys(b for i, a, b in trials if b not in bank))
    if prepare:
        save(work / "extra.json", need)
        print(len(need))
        return
    if need != load(work / "extra.json"):
        raise ValueError("alternate caption order drift")
    bank.update(zip(need, matrix(work / "extra.f32", len(need)), strict=True))
    x = unit(matrix(original / "sources.f32", 448))
    gaps = []
    for i, a, b in trials:
        sa, sb = unit(np.stack((bank[a], bank[b]))) @ x[i]
        gaps.append(float(sb - sa))
    save(
        work / "gaps.json",
        {
            "files": {
                f: sha(work / f) for f in ("extra.json", "extra.f32", "rankings.json")
            },
            "fresh": len(need),
            "gaps": gaps,
        },
    )


def recount(work):
    values = load(work / "gaps.json")
    if sha(work / "rankings.json") != values["files"]["rankings.json"]:
        raise ValueError("wrong predictions")
    labels = load(OLD / "gold.json")
    groups = {k: Counter() for k in ("dated", "also", "not", "all")}
    for (i, a, b), delta in zip(candidates(work), values["gaps"], strict=True):
        if not np.isfinite(delta) or abs(delta) > 2.0000001:
            raise ValueError("invalid cosine difference")
        f = labels[i]["fact"]
        first = parse(a)
        other = parse(b)
        choice = other if delta > 0 else first
        for group in (groups["all"], groups[labels[i]["group"]]):
            group.update(
                n=1,
                baseline=int(first == f),
                selected=int(choice == f),
                switched=int(delta > 0),
                oracle=int(f in (first, other)),
                repairs=int(choice == f != first),
                losses=int(first == f != choice),
                count_correct=int(choice["count"] == f["count"]),
                count_repairs=int(choice["count"] == f["count"] != first["count"]),
                count_losses=int(first["count"] == f["count"] != choice["count"]),
            )
    return groups


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("prepare", "score", "check"))
    p.add_argument("work", type=Path)
    p.add_argument("--original", type=Path)
    p.add_argument("--primary", type=Path)
    a = p.parse_args()
    if a.action != "check":
        if not (a.original and a.primary):
            p.error("supply both archives")
        run(a.work, a.original, a.primary, a.action == "prepare")
    if a.action != "prepare":
        results = recount(a.work)
        if a.action == "check":
            if results != load(a.work / "alternative.json"):
                raise ValueError("count-only intervention drift")
        else:
            save(a.work / "alternative.json", results)
        print(results)
