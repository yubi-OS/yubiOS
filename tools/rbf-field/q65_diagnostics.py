"""Paired mechanisms and candidate ceilings. Never used in ranking."""

from collections import Counter, defaultdict

from q53_data import save
from q55_freeze import digest
from q65_panel import FAMILIES
from q65_run import CONFIRM, D_CONFIRM, DEFAULT, FINAL, Q65B, Q65C, Q65D
from q65_score import prediction, record, whole


def classify(r, bank, arm):
    entry = bank[digest(r["text"])]
    pred = entry["frames"].get(arm)
    target = r["facts"][0]
    if not pred:
        return "route"
    if pred == target:
        return "correct"
    if target not in entry["offered"][: 9 if arm in Q65D.narrow else 29]:
        return "unavailable"
    fields = {k for k in target if pred[k] != target[k]}
    if fields == {"actor", "recipient"}:
        return "reversal"
    if len(fields) == 1:
        return next(iter(fields))
    return "mixed"


def diagnostics(folder, *, guarded=False, trial=DEFAULT):
    rows, bank = record(folder, guarded=guarded, trial=trial)
    errors = defaultdict(lambda: defaultdict(Counter))
    contrast = defaultdict(lambda: defaultdict(Counter))
    cells = defaultdict(lambda: defaultdict(Counter))
    joint = defaultdict(Counter)
    paired = defaultdict(dict)
    for r in rows:
        kind = r["type"]
        if kind in FAMILIES:
            paired[kind, r["block"], r["form"], r["flip"], r["facts"][0]["negative"]][
                r["view"]
            ] = r
        if kind not in FAMILIES and kind != "single":
            continue
        label = kind if r.get("view") != "clean" else kind + "_clean"
        for arm in trial.arms:
            errors[label][arm][classify(r, bank, arm)] += 1
            if kind in FAMILIES and r["view"] != "clean":
                decision = whole(r, bank, arm)
                for feature in ("form", "before"):
                    name = f"{kind}-{feature}-{r[feature]}"
                    cells[name][arm].update(
                        {
                            k: decision[k]
                            for k in ("n", "exact", "verb", "direction", "negative")
                        }
                    )
        a = whole(r, bank, "nine")["exact"]
        b = whole(r, bank, trial.target)["exact"]
        offered = whole(r, bank, "nine")["offered"]
        joint[label].update(
            recovered_missing=int(b and not offered),
            reranked=int(b and offered and not a),
            lost=int(a and not b),
            net=b - a,
        )
    for key, d in paired.items():
        if set(d) != {"clean", "cue", "neutral"}:
            raise ValueError("missing contrast")
        for arm in trial.arms:
            cue, neutral, clean = [
                bank[digest(d[x]["text"])]["frames"].get(arm)
                for x in ("cue", "neutral", "clean")
            ]
            gold = d["cue"]["facts"][0]
            both = bool(cue and neutral)
            contrast[key[0]][arm].update(
                n=1,
                both_emitted=int(both),
                changed=int(cue != neutral),
                both_exact=int(cue == neutral == gold),
                polarity_changed=int(both and cue["negative"] != neutral["negative"]),
                predicate_changed=int(both and cue["verb"] != neutral["verb"]),
                sender_changed=int(both and cue["actor"] != neutral["actor"]),
                clean_lost=int(clean == gold and cue != gold),
                clean_repaired=int(clean != gold and cue == gold),
            )
    failed = []
    by_type = defaultdict(Counter)
    for r in rows:
        if r["type"] not in ("single", "dual", "empty", "open", "guard", "two"):
            continue
        bound = prediction(r, bank, "bound")
        direct = prediction(r, bank, "direct")
        if trial in (Q65B, Q65C, CONFIRM, FINAL, Q65D, D_CONFIRM):
            by_type[r["type"]].update(
                n=1,
                direct_error=int(direct != r["facts"]),
                bound_error=int(bound != r["facts"]),
                lost_at_binding=int(direct == r["facts"] and bound != direct),
            )
        elif bound != r["facts"]:
            failed.append({"id": r["id"], "direct": direct, "bound": bound})
    result = {
        "errors": errors,
        "edits": contrast,
        "cells": cells,
        "expansion": joint,
        "source_failures": by_type
        if trial in (Q65B, Q65C, CONFIRM, FINAL, Q65D, D_CONFIRM)
        else failed,
    }
    save(folder / "diagnostics.json", result)
    return result
