"""Post-lock Q60 counterfactual. Toggle only the unrelated background clause.

Use the menu generated for the original text at both ends of every comparison.
Regeneration is a reach-only diagnostic and may never change that menu.
"""

import json
from pathlib import Path

from q53_data import load, sha
from q55_data import batches
from q55_freeze import digest
from q60_verify import read, toggle_background


def inventory(folder):
    source = folder / "panel.json"
    if sha(source) != load(folder / "audit.json")["sha256"]:
        raise ValueError("panel drift")
    texts = [r["text"] for r in load(source)]
    mapping = {}
    for t in texts:
        r = read(t)
        if r is None:
            raise ValueError("unsupported source")
        u = toggle_background(t, r)
        new = read(u)
        if (
            new is None
            or r["frame"] != new["frame"]
            or new["background_negative"] == r["background_negative"]
            or toggle_background(u, new) != t
        ):
            raise ValueError("background edit changed target")
        mapping[t] = u
    if (
        not mapping
        or len(set(mapping.values())) != len(texts)
        or set(mapping.values()) & mapping.keys()
    ):
        raise ValueError("duplicate or exposed edit")
    keys = sorted(mapping.values(), key=digest)
    lock = {
        "panel": sha(source),
        "count": len(keys),
        "keys": digest("\n".join(keys)),
        "pairs": digest(
            "\n".join(
                digest(t) + digest(mapping[t]) for t in sorted(mapping, key=digest)
            )
        ),
        "scope": "toggle background only, freeze original menus, compare source and edited vector, independently recompute proposal reach",
    }
    return mapping, keys, lock


def prepare(folder):
    folder = Path(folder)
    _, keys, lock = inventory(folder)
    batches(folder, "background", keys)
    return lock


def fields(pred):
    if pred is None:
        return dict.fromkeys(("polarity", "direction", "verb", "fact"))
    return {
        "polarity": pred["negative"],
        "direction": (pred["actor"], pred["recipient"]),
        "verb": pred["verb"],
        "fact": pred,
    }


def summary(rows):
    """Always orient a pair from clear background to unrelated denial."""
    if not rows:
        raise ValueError("no comparisons")
    metrics = {}
    for key in fields(None):
        a, b, g = map(
            list,
            zip(
                *(
                    (
                        fields(r["clear"])[key],
                        fields(r["denied"])[key],
                        fields(r["gold"])[key],
                    )
                    for r in rows
                ),
                strict=True,
            ),
        )
        good = [x == y for x, y in zip(a, g, strict=True)]
        other = [x == y for x, y in zip(b, g, strict=True)]
        metrics[key] = {
            "clear": sum(good),
            "denied": sum(other),
            "original": sum(
                other[i] if r["origin_negative"] else good[i]
                for i, r in enumerate(rows)
            ),
            "edited": sum(
                good[i] if r["origin_negative"] else other[i]
                for i, r in enumerate(rows)
            ),
            "both": sum(i and j for i, j in zip(good, other, strict=True)),
            "changed": sum(i != j for i, j in zip(a, b, strict=True)),
            "gained": sum(not i and j for i, j in zip(good, other, strict=True)),
            "lost": sum(i and not j for i, j in zip(good, other, strict=True)),
        }
    return {
        "rows": len(rows),
        "non_event": sum(r["non_event"] for r in rows),
        "available": sum(r["available"] for r in rows),
        "caption_changes": sum(r["changed"] for r in rows),
        **metrics,
    }


def compare_choices(group, source_is_negative, frames, indices, gold):
    first, second = indices[::-1] if source_is_negative else indices
    return {
        "gold": gold,
        "origin_negative": source_is_negative,
        "clear": frames[first],
        "denied": frames[second],
        "changed": first != second,
        "non_event": group["route"] != "event",
        "available": gold in frames,
    }


def report(folder, weights):
    from collections import Counter, defaultdict

    import numpy as np
    import torch
    from q55b_generate import Generator
    from q56v_acquire import verify
    from q57_cache import stream
    from q60_acquire import expand
    from q60_acquire import read as read_bank
    from q60_head import predict, validate
    from q60_panel import ROOT

    folder, weights = Path(folder), Path(weights)
    torch.set_num_threads(1)
    mapping, keys, lock = inventory(folder)
    original, groups, bank, _ = read_bank(folder)
    alt, receipts = stream(folder, "background")
    root = ROOT if len(keys) == 512 else ROOT / "replica"
    if (
        load(root / "background-lock.json") != lock
        or list(alt) != keys
        or original.keys() != mapping.keys()
        or bank.keys() & alt.keys()
    ):
        raise ValueError("counterfactual inputs changed")
    model = load(ROOT / "model.json")
    if (
        sha(folder / "q60.npz") != model["model"]
        or sha(weights / "direction.npz") != model["q56"]
    ):
        raise ValueError("reader drift")
    with np.load(folder / "q60.npz", allow_pickle=False) as f:
        state = dict(f)
    validate(state)
    baseline = verify(weights)
    gen = Generator(weights)
    records = defaultdict(list)
    proposals = Counter()
    trace = []
    for t, u in mapping.items():
        src = original[t]
        edit = alt[u]
        group = groups[digest(t)]
        # Alternate proposal is strictly diagnostic. It never enters a selection.
        other = gen.propose(edit)
        source = read(t)
        neg = source["background_negative"]
        gold = source["frame"]
        clear, denied = (other, group) if neg else (group, other)
        proposals["route_changes"] += clear["route"] != denied["route"]
        proposals["menu_changes"] += clear["options"] != denied["options"]
        for size, scope in ((9, "frozen"), (13, "expanded")):
            reach = []
            for condition, g in (("clear", clear), ("denied", denied)):
                has = gold in [
                    opt["frame"] for opt in (g if size == 9 else expand(g))["options"]
                ]
                proposals[scope + "_" + condition] += has
                reach.append(has)
            proposals[scope + "_lost"] += reach[0] and not reach[1]
            proposals[scope + "_gained"] += not reach[0] and reach[1]
            g = group if size == 9 else expand(group)
            vectors = np.stack([bank[o["text"]] for o in g["options"]])
            frames = [o["frame"] for o in g["options"]]
            choices = {
                "q56": [baseline.select(x, g, vectors)["index"] for x in (src, edit)],
                "joint60": [
                    predict(state, x, g, vectors, expanded=size == 13)
                    for x in (src, edit)
                ],
            }
            trace.append([digest(t), size, choices])
            for reader, ix in choices.items():
                records[reader + "_" + str(size)].append(
                    compare_choices(g, neg, frames, ix, gold)
                )
    results = {}
    for name, rows in records.items():
        results[name] = {
            "all": summary(rows),
            "by_original": {
                key: summary([r for r in rows if r["origin_negative"] == flag])
                for key, flag in (("clear", False), ("denied", True))
            },
            "by_target": {
                key: summary([r for r in rows if r["gold"]["negative"] == flag])
                for key, flag in (("affirm", False), ("deny", True))
            },
        }
    return {
        "lock": lock,
        "batches": receipts,
        "fixed": results,
        "regenerated": dict(proposals),
        "indices": digest(json.dumps(trace, sort_keys=True, separators=(",", ":"))),
    }
