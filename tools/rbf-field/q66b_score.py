"""Public vector recount from menus, chosen positions, gap signs and returns."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q53_data import load, save
from q55b_generate import parse
from q66_switch_run import ARMS, orient
from q66b_alternative import alternate
from q66b_run import NAMES


def paired(a, b):
    x = np.asarray(a, dtype=int)
    y = np.asarray(b, dtype=int)
    d = x - y
    clusters = d.reshape(64, 48).mean(axis=1)
    draw = np.random.default_rng(6624342).integers(64, size=(20000, 64))
    lower = float(np.quantile(clusters[draw].mean(1), 0.05 / 12))
    return {
        "gain": float(d.mean()),
        "lower": lower,
        "positive": lower > 0,
        "fixed": int((d == 1).sum()),
        "broken": int((d == -1).sum()),
        "dyads_up": int(sum(clusters > 0)),
        "dyads_down": int(sum(clusters < 0)),
    }


def score(work):
    rows = load(work / "vector-rows.json")
    caps = load(work / "captions.json")
    returned = load(work / "returned.json")
    gaps = load(work / "cosine.json")
    gold = load(work / "trial-labels.json")
    if len(gold) != 3072 or len(set(caps)) != len(caps):
        raise ValueError("panel size or table")
    parsed = list(map(parse, caps))
    if not all(parsed):
        raise ValueError("invalid caption")
    by = defaultdict(Counter)
    arms = defaultdict(Counter)
    hit = defaultdict(lambda: defaultdict(list))
    for i, (r, g, delta) in enumerate(zip(rows, gold, gaps, strict=True)):
        first, second, count, day, plain, day0, upgrade, m, n, ix, choices = r
        f = g["fact"]
        if g["block"] != i // 48:
            raise ValueError("cluster order")
        if not m and (n or choices or delta is not None):
            raise ValueError("missing row")
        base = NAMES.index("q65e_29")
        if m:
            if not (
                len(m) == len(n) == 29
                and len(ix) == 7
                and len(choices) == 9
                and len(delta) == 8
                and np.isfinite(delta).all()
                and delta[base] == 0
            ):
                raise ValueError("invalid comparison")
            for k, j in enumerate(ix):
                if (
                    not 0 <= j < (9 if k in (0, 2) else 29)
                    or choices[k] != (n if k == 6 else m)[j]
                ):
                    raise ValueError("index drift")
            for a, b in zip(m, n, strict=True):
                if (
                    not (0 <= a < len(caps) and 0 <= b < len(caps))
                    or parsed[a]["count"] != first
                    or parsed[b] != {**parsed[a], "count": count}
                ):
                    raise ValueError("different field changed")
            selected = caps[choices[base]]
            alt = alternate(selected, second)
            for k, change in ((7, delta[-1] > 0), (8, upgrade)):
                if caps[choices[k]] != (alt if change else selected):
                    raise ValueError("runner decision drift")
        for label in (
            "all",
            g["regime"],
            "passive" if g["passive"] else "active",
            ("proposal_first", "proposal_last", "isolated")[
                {1: 0, 2: 1}.get(g["block"] % 4, 2)
            ],
        ):
            by[label].update(
                n=1,
                old=first == f["count"],
                top2=f["count"] in (first, second),
                plain=plain == f["count"],
                new=count == f["count"],
                day=day == g["day"],
                plain_day=day0 == g["day"],
                joint=(day == g["day"] and count == f["count"]),
                old_day_intrusion=(first == g["day"] and first != f["count"]),
                new_day_intrusion=(count == g["day"] and count != f["count"]),
            )
        for k, arm in enumerate(NAMES):
            offered = m[:9] if k in (0, 2) else n if k == 6 else m
            direct = passive = back = None
            reachable = any(parsed[t] == f for t in offered)
            if m:
                if k in (7, 8):
                    reachable |= parse(alt) == f
                key = choices[k]
                direct = parsed[key]
                actor, gap, read, _dist = returned[str(key)]
                passive = orient(direct, actor)
                if (
                    gap > 1e-12 and actor != min(direct["actor"], direct["recipient"])
                ) or (
                    gap < -1e-12 and actor != max(direct["actor"], direct["recipient"])
                ):
                    raise ValueError("sender margin drift")
                t = read[k if arm in ARMS else base]
                back = parse(t) if t else None
            if direct == f and not reachable:
                raise ValueError("impossible recovery")
            arms[arm].update(
                offered=reachable,
                stable_wrong=(direct is not None and back == direct and direct != f),
                same=(direct is not None and back == direct),
                lost=(direct == f and back != f),
                recovered=(direct != f and back == f),
            )
            for stage, y in (
                ("direct", direct),
                ("passive", passive),
                ("second", back),
            ):
                hit[stage][arm].append(y == f)
                arms[arm][stage] += y == f
                if y:
                    for field in (
                        "actor",
                        "recipient",
                        "count",
                        "verb",
                        "item",
                        "negative",
                    ):
                        arms[arm][stage + "_" + field] += y[field] == f[field]
            for label in (
                g["regime"],
                "passive_voice" if g["passive"] else "active_voice",
                "isolated" if g["block"] % 4 in (0, 3) else "competing",
            ):
                arms[arm]["second_" + label] += back == f
    comparisons = {
        stage: {
            other: paired(block["dated"], block[other])
            for other in ("q65e_29", "switch", "predicate")
        }
        for stage, block in hit.items()
    }
    return {
        "arms": arms,
        "heads": by,
        "comparisons": comparisons,
        "routes": sum(bool(r[-1]) for r in rows),
        "positive_runner_cosines": sum(bool(x) and x[-1] > 0 for x in gaps),
        "learned_changes": sum(bool(r[-1]) and r[6] for r in rows),
        "draws": 20000,
        "clusters": 64,
        "seed": 6624342,
        "tail": 0.05 / 12,
        "qualified_delivery": 0,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    args = p.parse_args()
    save(args.work / "vector-results.json", score(args.work))
