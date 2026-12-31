"""Recount Q66c directly from public menu IDs, score differences and receiver rows."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q53_data import load, save
from q55b_generate import parse
from q66_switch_run import orient
from q66c_panel import ROOT


def compare(x, y):
    d = np.asarray(x, dtype=int) - np.asarray(y, dtype=int)
    by_pair = d.reshape(32, 16).mean(axis=1)
    draws = np.random.default_rng(6635432).integers(32, size=(20000, 32))
    return {
        "gain": float(d.mean()),
        "description_95": np.quantile(by_pair[draws].mean(1), [0.025, 0.975]).tolist(),
        "fixed": int(sum(d == 1)),
        "broken": int(sum(d == -1)),
        "positive_blocks": int(sum(by_pair > 0)),
        "negative_blocks": int(sum(by_pair < 0)),
    }


def switch(p):
    if p is None:
        return 0
    if len(p) != 3 or not np.isfinite(p).all() or min(p) < 0 or abs(sum(p) - 1) > 1e-10:
        raise ValueError("invalid probabilities")
    return 2 if p[1] > 2 * p[2] else 0


def score(work):
    raw = load(ROOT / "labels.json")
    gold = [r for r in raw if r["fact"]]
    delivery = load(work / "delivery.json")
    words = load(work / "captions.json")
    frames = list(map(parse, words))
    trace = load(work / "transport.json")
    arms = trace["arms"]
    if (
        arms != ["original", "paired", "ordinary", "selective"]
        or len(gold) != 512
        or len(words) != len(set(words))
        or not all(frames)
    ):
        raise ValueError("wrong pilot schema")
    chart = Counter()
    stats = defaultdict(lambda: defaultdict(Counter))
    outcomes = defaultdict(list)
    keys = set()
    changes = Counter()
    for i, (r, record, margins) in enumerate(
        zip(gold, load(work / "orders.json"), trace["margins"], strict=True)
    ):
        if r["block"] != i // 16:
            raise ValueError("wrong cluster")
        f = r["fact"]
        if record:
            menus, picks, p, idx, gaps = record
            if len(menus) != 3 or len(picks) != 3 or switch(p) != idx:
                raise ValueError("wrong action")
            a = np.asarray(gaps)
            if (
                a.shape != (3, 29)
                or not np.isfinite(a).all()
                or (np.abs(a) > 2.00000001).any()
                or a[0, picks[0]] != 0
            ):
                raise ValueError("cosine origin")
            for m, j in zip(menus, picks, strict=True):
                if (
                    len(set(m)) != 29
                    or len(m) != 29
                    or not 0 <= j < 29
                    or min(m) < 0
                    or max(m) >= len(words)
                ):
                    raise ValueError("positions")
                if len({frames[t]["count"] for t in m}) != 1:
                    raise ValueError("mixed counts")
                if any(
                    frames[b] != {**frames[c], "count": frames[b]["count"]}
                    for b, c in zip(m, menus[0], strict=True)
                ):
                    raise ValueError("changed binding")
            if (menus[0] == menus[2]) != (p is None):
                raise ValueError("agreement")
            changes["switched"] += idx == 2
            changes["disagreements"] += p is not None
            pair = sorted(frames[menus[0][0]][n] for n in ("actor", "recipient"))
            if pair == sorted([f["actor"], f["recipient"]]):
                chart["eligible"] += 1
                for stage, v in zip(trace["stages"], margins, strict=True):
                    chart[stage] += v * (1 if pair[0] == f["actor"] else -1) > 0
        for j, arm in enumerate(arms):
            direct = passive = final = None
            eligible = False
            if record:
                h = j if j < 3 else idx
                m = menus[h]
                key = m[picks[h]]
                keys.add(str(key))
                direct = frames[key]
                eligible = any(f == frames[t] for t in m)
                actor, gap, second, pos, offsets, distance = delivery[str(key)]
                passive = orient(direct, actor)
                names = sorted([direct["actor"], direct["recipient"]])
                if actor != names[int(gap < 0)]:
                    raise ValueError("passive sender margin")
                if second:
                    if not (
                        len(second) == len(offsets) == 29
                        and 0 <= pos < 29
                        and offsets[pos] == 0
                        and np.isfinite(offsets).all()
                        and -1e-12 <= distance <= 2 + 1e-12
                    ):
                        raise ValueError("invalid return menu")
                    final = parse(second[pos])
                    if not final:
                        raise ValueError("malformed delivery")
            outcomes[arm].append(f == final)
            for group in ("all", r["kind"]):
                dst = stats[group][arm]
                dst.update(
                    n=1,
                    missing=int(not record),
                    count=int(bool(direct) and direct["count"] == f["count"]),
                    offered=int(eligible),
                    direct=int(f == direct),
                    passive=int(f == passive),
                    second=int(f == final),
                    stable_wrong=int(bool(final) and direct == final != f),
                )
                for name in f:
                    dst["returned_" + name] += bool(final) and final[name] == f[name]
    if keys != set(delivery):
        raise ValueError("receiver key set")
    return {
        "stats": stats,
        "decisions": changes,
        "chart": chart,
        "paired": {a: compare(outcomes["selective"], outcomes[a]) for a in arms[:-1]},
        "clusters": 32,
        "draws": 20000,
        "seed": 6635432,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path, nargs="?")
    args = p.parse_args()
    out = score(args.work or ROOT)
    if args.work:
        save(args.work / "vector.json", out)
    elif out != load(ROOT / "vector.json"):
        raise ValueError("replay differs")
    print(out["decisions"], out["paired"])
