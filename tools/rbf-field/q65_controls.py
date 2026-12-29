"""Descriptive leave-one-component-out checks with no tuning or additional keys."""

from collections import Counter

import numpy as np
from q53_data import load, save
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q57_cache import stream
from q65_panel import FAMILIES
from q65_reader import ANCHOR, Reader, rank
from q65_run import ARMS, inputs

CONTROLS = (
    "full",
    "no_order",
    "no_role",
    "no_sign",
    "no_verb",
    "no_background",
    "pure_cosine",
)


def indices(reader, x, frames, keys):
    x = unit(x)[0]
    cos = unit(keys) @ x
    if cos.max() >= ANCHOR:
        return [int(cos.argmax())] * len(CONTROLS)
    _, main, cross = reader.evidence(x)
    prior = main + cross
    sign = float(x @ reader.axis + reader.bias)
    scores = (x - reader.center) @ reader.fields + reader.intercept
    result = []
    for variant in CONTROLS:
        v = scores.copy()
        r = prior
        s = sign
        if variant == "no_order":
            v[39] = 0
        if variant == "no_role":
            v[:32] = 0
            r = np.zeros_like(prior)
        if variant == "no_sign":
            v[38] = s = 0
        if variant == "no_verb":
            v[32:38] = v[40:] = 0
        if variant == "no_background":
            # Suppress the clean-utterance blend and always read the target.
            v[40:] = 1
        result.append(
            int(cos.argmax())
            if variant == "pure_cosine"
            else rank(v, r, s, frames, cos)[0]
        )
    return result


def run(folder, weights):
    src, _ = inputs(folder, weights)
    bank, _ = stream(folder, "keys")
    reader = Reader(weights, folder / "q65.npz")
    keys = list(bank)
    menus = load(folder / "menu.json")
    picks = load(folder / "picks.json")
    report = {}
    for r in load(folder / "panel.json"):
        name = r["type"]
        if name in FAMILIES:
            name += "_" + ("clean" if r["view"] == "clean" else "competition")
        elif name != "single":
            continue
        k = digest(r["text"])
        m = menus[k]
        for n, arm in ((9, "nine"), (29, "q65")):
            counts = report.setdefault(name + "_" + arm, Counter())
            counts["n"] += 1
            if not m:
                continue
            captions = [keys[j] for j in m[:n]]
            fs = [parse(t) for t in captions]
            selected = indices(
                reader, src[r["text"]], fs, np.stack([bank[t] for t in captions])
            )
            if selected[0] != picks[k][ARMS.index(arm)]:
                raise ValueError("ablation baseline drift")
            for tag, j in zip(CONTROLS, selected, strict=True):
                counts[tag] += int(fs[j] == r["facts"][0])
    save(folder / "controls.json", report)
    return report
