"""Paired one-word changes to the shelved proposal. Keep the target sentence fixed."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from q53_data import load, save, sha
from q55b_generate import Generator, parse
from q63_predicate import AllVerbs
from q64_run import menu
from q65e_reader import Reader
from q66_expand import VERBS, caption, decide, evaluate
from q66_paraphrase import add, inputs, views
from q66_switch import matrix


def controls(work):
    for s, row in views(work):
        if row["group"] == "competition":
            for verb in ("sort", "send", "lend"):
                yield (
                    s.replace("to mail more", f"to {verb} more", 1),
                    {**row, "group": verb},
                )


def audit(work, frames, picks, labels):
    prior = load(work / "paraphrase-results.json")
    old = list(zip(prior["frames"][2::3], prior["choices"][2::3], strict=True))
    results = {}
    same = 0
    aligned = 0
    for i, (start, decision) in enumerate(old):
        rows = [("mail", start, decision)] + [
            (labels[j]["group"], frames[j], picks[j]) for j in range(3 * i, 3 * i + 3)
        ]
        gold = labels[3 * i]["fact"]
        selected = {}
        for verb, frame, ids in rows:
            guess = {**frame, "verb": VERBS[ids[1]]} if frame else None
            selected[verb] = guess
            c = results.setdefault(verb, Counter())
            c.update(
                exact=int(guess == gold),
                picked_distractor=int(bool(guess) and guess["verb"] == verb),
                picked_mail=int(bool(guess) and guess["verb"] == "mail"),
            )
        same += int(all(g == gold for g in selected.values()))
        aligned += int(
            all(
                selected[v] and selected[v]["verb"] == v
                for v in ("mail", "send", "lend")
            )
        )
        for v in ("mail", "send", "lend"):
            results[v].update(
                lost_from_sort=int(selected["sort"] == gold and selected[v] != gold),
                recovered_from_sort=int(
                    selected["sort"] != gold and selected[v] == gold
                ),
            )
    if len(old) != 32 or len(labels) != 96:
        raise ValueError("paired cohort mismatch")
    return {
        "per_word": results,
        "all_four_correct": same,
        "followed_all_three_available_verbs": aligned,
    }


def run(stage, work, primary, weights):
    texts, labels = zip(*controls(work))
    if stage == "prepare":
        save(work / "edits.json", list(texts))
        return
    bank, _, _ = inputs(work, primary)
    for tag in ("phrkeys", "phrverbs"):
        names = load(work / (tag + ".json"))
        bank.update(zip(names, matrix(work / (tag + ".f32"), len(names)), strict=True))
    if list(texts) != load(work / "edits.json"):
        raise ValueError("edit order changed")
    x = matrix(work / "edits.f32", len(texts))
    gen = AllVerbs(Generator(weights))
    menus = [menu(gen, z) for z in x]
    add(work, "editkeys", menus, bank, stage == "menus")
    if stage == "menus":
        return
    reader = Reader(weights)
    frames = []
    for z, m in zip(x, menus, strict=True):
        if not m:
            frames.append(None)
            continue
        opts = {
            "route": "event",
            "options": [{"text": s, "frame": parse(s)} for s in m],
        }
        frames.append(reader.select(z, opts, np.stack([bank[s] for s in m]))["frame"])
    active = [[caption(f, v) for v in VERBS] if f else [] for f in frames]
    add(work, "editverbs", active, bank, stage == "verbs")
    if stage == "verbs":
        return
    picks = [decide(z, m, bank) for z, m in zip(x, active, strict=True)]
    result = audit(work, frames, picks, labels)
    print(result)
    save(
        work / "interference.json",
        {
            "paired": result,
            "counts": evaluate(frames, picks, labels),
            "frames": frames,
            "choices": picks,
            "prior": sha(work / "paraphrase-results.json"),
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("prepare", "menus", "verbs", "score"))
    for name in ("work", "primary", "weights"):
        p.add_argument(name, type=Path)
    torch.set_num_threads(1)
    run(**vars(p.parse_args()))
