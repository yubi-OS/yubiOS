"""Diagnose exact-caption overlap without changing the frozen 14-way chooser."""

import argparse
from pathlib import Path

import numpy as np
import torch
from q53_data import load, save, sha
from q55b_generate import Generator, parse
from q63_predicate import AllVerbs
from q64_run import menu
from q65e_reader import Reader
from q66_expand import FORMS, VERBS, caption, decide, evaluate, setup
from q66_switch import matrix, required


def views(work):
    rows = load(work / "gold.json")
    texts = load(work / "sources.json")
    result = []
    for text, row in zip(texts, rows, strict=True):
        if row["group"] != "new_verb":
            continue
        f = row["fact"]
        if caption(f, f["verb"]) != text:
            raise ValueError("changed literal control")
        a, b, n, it, v = (f[k] for k in ("actor", "recipient", "count", "item", "verb"))
        action = "did not " + v if f["negative"] else FORMS[v]
        part = ("not " if f["negative"] else "") + FORMS[v]
        for g, x in [
            ("fronted", f"To {b}, {a} {action} {n} {it}."),
            ("passive", f"{n} {it} were {part} to {b} by {a}."),
            ("competition", f"The proposal to mail more {it} was shelved. {text}"),
        ]:
            result.append((x, {**row, "group": g}))
    if len({s for s, _ in result}) != 96:
        raise ValueError("wrong paraphrase count")
    return result


def inputs(work, primary):
    _, _, bank, need, _ = setup(work, primary)
    bank.update(zip(need, matrix(work / "expand.f32", len(need)), strict=True))
    texts = load(work / "paraphrase.json")
    return bank, texts, matrix(work / "paraphrase.f32", len(texts))


def add(work, tag, menus, bank, prepare):
    need = required(menus, bank)
    if prepare:
        save(work / (tag + ".json"), need)
        print(tag, len(need))
        return
    if load(work / (tag + ".json")) != need:
        raise ValueError("key order mismatch")
    bank.update(zip(need, matrix(work / (tag + ".f32"), len(need)), strict=True))


def run(stage, work, primary, weights):
    if stage == "prepare":
        save(work / "paraphrase.json", [s for s, _ in views(work)])
        return
    bank, texts, x = inputs(work, primary)
    generator = AllVerbs(Generator(weights))
    menus = [menu(generator, z) for z in x]
    add(work, "phrkeys", menus, bank, stage == "menus")
    if stage == "menus":
        return
    model = Reader(weights)
    frames = []
    for z, m in zip(x, menus, strict=True):
        if not m:
            frames.append(None)
            continue
        proposal = {
            "route": "event",
            "options": [{"text": s, "frame": parse(s)} for s in m],
        }
        pick = model.select(z, proposal, np.stack([bank[s] for s in m]))
        frames.append(pick["frame"])
    options = [[caption(f, v) for v in VERBS] if f else [] for f in frames]
    add(work, "phrverbs", options, bank, stage == "verbs")
    if stage == "verbs":
        return
    picks = [decide(z, m, bank) for z, m in zip(x, options, strict=True)]
    rows = views(work)
    if texts != [s for s, _ in rows] or any(
        s in m for s, m in zip(texts, options, strict=True)
    ):
        raise ValueError("source overlap or identity caption in intervention")
    labels = [r for _, r in rows]
    report = evaluate(frames, picks, labels)
    save(
        work / "paraphrase-results.json",
        {
            "groups": report,
            "frames": frames,
            "choices": picks,
            "new_inputs": {
                p.name: sha(p)
                for stem in ("paraphrase", "phrkeys", "phrverbs")
                for p in (work / (stem + ".json"), work / (stem + ".f32"))
            },
        },
    )
    for g, data in report.items():
        s = data["active14"]
        print(g, s["n"], s["offered"], s["verb"], s["exact"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "menus", "verbs", "score"))
    for name in ("work", "primary", "weights"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    run(**vars(args))
