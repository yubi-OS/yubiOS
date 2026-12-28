"""Public post-lock evaluation. The unit of uncertainty is a whole event."""

from collections import Counter
from functools import lru_cache

import numpy as np
from nexus_replay import require
from q53_data import load, sha
from q55_freeze import digest
from q55b_generate import parse
from q60_panel import ROOT, check
from q60_replica import check as check_replica
from q60_run import ARMS

frame = lru_cache(maxsize=8192)(parse)
N_DRAWS = 20000


def read(folder):
    def get(name):
        return load(folder / (name + ".json"))

    rows = get("panel")
    (check if len(rows) == 512 else check_replica)(rows)
    verify = {
        "audit": {"panel": "sha256"},
        "lists": {"menu": "menu"},
        "return-lock": {"menu": "menu", "lists": "lists", "selected": "selected"},
        "delivery-lock": {"return-lock": "return", "received": "received"},
    }
    for lock, names in verify.items():
        for name, key in names.items():
            require(get(lock)[key] == sha(folder / (name + ".json")), "drift " + name)
    require(get("return-lock")["model"] == sha(ROOT / "model.json"), "changed fit")
    ids = [digest(r["text"]) for r in rows]
    menu, selected, received = map(get, ("menu", "selected", "received"))
    require(set(ids) == menu.keys() == selected.keys(), "coverage")
    require(
        {s for v in selected.values() for s in v.values()} == received.keys(),
        "return coverage",
    )
    for k in ids:
        require(selected[k].keys() == set(ARMS), "missing treatment")
        require(
            1 <= len(menu[k]) <= 13 and len(menu[k]) == len(set(menu[k])),
            "invalid list",
        )
        for name, s in selected[k].items():
            require(
                s in (menu[k] if name.endswith("x") else menu[k][:9]),
                "unavailable caption",
            )
    return rows, [menu[k] for k in ids], [selected[k] for k in ids], received


def randomization(blocks):
    """Exact paired sign-flip tail via integer convolution, including zero effects."""
    hist = Counter({0: 1})
    for b in map(int, blocks):
        step = Counter()
        for value, count in hist.items():
            step[value + b] += count
            step[value - b] += count
        hist = step
    threshold = abs(sum(blocks))
    return sum(n for value, n in hist.items() if abs(value) >= threshold) / 2 ** len(
        blocks
    )


def counts(a):
    x = np.array(a, dtype=bool).reshape(-1, 2, 2, 4)
    return {
        "hits": int(x.sum()),
        "strata": x.reshape(-1, 8, 16).sum((1, 2)).tolist(),
        "polarity": x.sum((0, 2, 3)).tolist(),
        "cells": x.sum((0, 1, 2)).tolist(),
        "both_polarities": int(x.all(1).sum()),
        "both_roles": int(x.all(2).sum()),
        "perfect_events": int(x.all((1, 2, 3)).sum()),
    }


def contrast(x, y, samples):
    delta = x.astype(int) - y.astype(int)
    blocks = delta.reshape(samples.shape[1], -1).sum(1)
    dist = 100 * blocks[samples].sum(1) / delta.size
    return {
        "repairs": int((delta > 0).sum()),
        "harms": int((delta < 0).sum()),
        "difference_pp": float(100 * delta.mean()),
        "interval_pp": np.quantile(dist, [0.025, 0.975]).tolist(),
        "sign_flip_two_sided": randomization(blocks),
        "event_differences": blocks.tolist(),
    }


def evaluate(folder):
    rows, menus, choices, returned = read(folder)
    gold = [r["gold"] for r in rows]
    n = len(rows)
    samples = np.random.default_rng(606000 + n).integers(
        0, 8, (N_DRAWS, n // 16)
    ) + 8 * (np.arange(n // 16) // 8)
    offered = {}
    for k, size in (("frozen", 9), ("expanded", 13)):
        offered[k] = np.array(
            [f in map(frame, opts[:size]) for f, opts in zip(gold, menus, strict=True)]
        )
    flags = {}
    results = {}
    for name in ARMS:
        texts = [r[name] for r in choices]
        pred = [frame(s) for s in texts]
        back = [frame(returned[s]["text"]) for s in texts]
        flags[name] = {}
        summary = {}
        for key, fields in (
            ("direction", ("actor", "recipient")),
            ("verb", ("verb",)),
            ("polarity", ("negative",)),
            ("payload", ("count", "item")),
            ("fact", tuple(gold[0])),
        ):
            hits = np.array(
                [
                    f is not None and all(f[k] == g[k] for k in fields)
                    for f, g in zip(pred, gold, strict=True)
                ]
            )
            summary[key] = counts(hits)
            flags[name][key] = hits
        released = flags[name]["fact"]
        available = offered["expanded" if name.endswith("x") else "frozen"]
        require(not np.any(released & ~available), "impossible recovery")
        flags[name]["pair"] = released.reshape(-1, 2, 8).all(1)
        same = np.array(
            [f is not None and f == b for f, b in zip(pred, back, strict=True)]
        )
        final = np.array([f == g for f, g in zip(back, gold, strict=True)])
        summary.update(
            missed_available=int((available & ~released).sum()),
            stable_frame=int(same.sum()),
            stable_errors=int((same & ~released).sum()),
            returned_correct=int(final.sum()),
            return_repairs=int((~released & final).sum()),
            return_harms=int((released & ~final).sum()),
            errors=dict(
                Counter(
                    "+".join(
                        key
                        for key in ("direction", "verb", "polarity", "payload")
                        if not flags[name][key][i]
                    )
                    for i in range(n)
                    if not released[i]
                )
            ),
            predicate_errors=dict(
                Counter(
                    g["verb"] + ">" + f["verb"]
                    for g, f in zip(gold, pred, strict=True)
                    if f and f["verb"] != g["verb"]
                )
            ),
            pair_actor_changes=sum(
                pred[i] is not None
                and pred[i + 8] is not None
                and pred[i]["actor"] != pred[i + 8]["actor"]
                for i in range(n)
                if i % 16 < 8
            ),
        )
        results[name] = summary
    comparisons = {}
    for a, b in (
        ("joint60", "q56"),
        ("joint60x", "q56x"),
        ("joint60x", "joint60"),
        ("q56x", "q56"),
        ("joint60", "role"),
        ("joint60", "fields"),
        ("gridx", "joint60x"),
    ):
        comparisons[a + "__" + b] = {
            k: contrast(flags[a][k], flags[b][k], samples)
            for k in ("direction", "fact", "pair", "polarity", "verb")
        }
    primary = comparisons["joint60__q56"]
    return {
        "reports": n,
        "arms": results,
        "offered": {k: counts(v) for k, v in offered.items()},
        "comparisons": comparisons,
        "both_lower_bounds_positive": all(
            primary[k]["interval_pp"][0] > 0 for k in ("direction", "fact")
        ),
        "return_unique": len(returned),
        "return_exact": sum(s == v["text"] for s, v in returned.items()),
        "return_frame": sum(
            frame(s) is not None and frame(s) == frame(v["text"])
            for s, v in returned.items()
        ),
    }
