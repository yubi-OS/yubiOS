"""Q66b inference. No test labels or test-time paired context."""

import argparse
from pathlib import Path

import numpy as np
from q53_data import load, save
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import Generator, parse
from q61_run import Frozen
from q63_predicate import AllVerbs
from q64_events import readback
from q64_run import chart, menu, passive
from q66_switch import matrix
from q66_switch_run import ARMS, add_stream, pick, readers
from q66b_alternative import alternate
from q66b_probe import OLD
from q66b_quantity import previous

NAMES = (*ARMS, "dated", "cosine30", "learned30")


def pair(s):
    f = parse(s)
    return tuple(sorted((f["actor"], f["recipient"])))


def first(work, weights, primary, original):
    bank = previous(primary, original)
    offers = load(work / "offers.json")
    keys = {s for m, n, *_ in offers for s in m + n}
    add_stream(work, "keys", sorted(keys - bank.keys(), key=digest), bank)
    models = readers(weights)
    heads = load(OLD / "switch-model.json")["heads"]
    selected = []
    charts = set()
    x = matrix(work / "trial.f32", len(offers))
    for row, (m, n, top, *_) in zip(x, offers, strict=True):
        if not m:
            selected.append([])
            continue
        charts.update(chart(pair(m[0])))
        ids, _ = pick(row, m, models, bank, heads)
        j = (
            ids["q65e_29"]
            if m == n
            else pick(row, n, models, bank, heads)[0]["q65e_29"]
        )
        selected.append(
            [*[ids[k] for k in ARMS], j, alternate(m[ids["q65e_29"]], top[1])]
        )
    return selected, charts, bank, x, offers, models, heads


def run(work, weights, primary, original, phase):
    import torch

    torch.set_num_threads(1)
    if phase == "first":
        chosen, charts, bank, _, offers, _, _ = first(work, weights, primary, original)
        save(work / "chosen.json", chosen)
        targets = {p[-1] for p in chosen if p}
        save(work / "extras.json", sorted(targets - bank.keys(), key=digest))
        needed = charts - bank.keys() - targets
        save(work / "roles.json", sorted(needed, key=digest))
        print("extra, charts", len(targets - bank.keys()), len(needed))
        return
    offers = load(work / "offers.json")
    chosen = load(work / "chosen.json")
    x = matrix(work / "trial.f32", len(offers))
    bank = previous(primary, original)
    keys = {s for m, n, *_ in offers for s in m + n}
    add_stream(work, "keys", sorted(keys - bank.keys(), key=digest), bank)
    targets = {p[-1] for p in chosen if p}
    add_stream(work, "extras", sorted(targets - bank.keys(), key=digest), bank)
    ids = {}

    def register(t):
        return ids.setdefault(t, len(ids))

    rows = []
    gaps = []
    for row, p, offer in zip(x, chosen, offers, strict=True):
        m, n, top, c, d, u, v, upgrade = offer
        if not p:
            rows.append([*top, c, d, u, v, upgrade, [], [], [], []])
            gaps.append(None)
            continue
        idx, j, r = p[:-2], p[-2], p[-1]
        a = m[idx[ARMS.index("q65e_29")]]
        b = n[j]
        if r != alternate(a, top[1]):
            raise ValueError("wrong runner")
        texts = [m[k] for k in idx] + [b, r]
        scores = unit(np.stack([bank[t] for t in texts])) @ unit(row)[0]
        diff = scores - scores[ARMS.index("q65e_29")]
        gaps.append(diff.tolist())
        picks = [*texts[:-1], r if diff[-1] > 0 else a, r if upgrade else a]
        rows.append(
            [
                *top,
                c,
                d,
                u,
                v,
                upgrade,
                [register(t) for t in m],
                [register(t) for t in n],
                idx + [j],
                [register(t) for t in picks],
            ]
        )
    save(work / "vector-rows.json", rows)
    save(work / "cosine.json", gaps)
    save(work / "captions.json", list(ids))
    keys = {list_id for r in rows for list_id in r[-1]}
    unique = [s for s, i in ids.items() if i in keys]
    gen = AllVerbs(Generator(weights))
    out = {s: menu(gen, bank[s]) for s in unique}
    a = {k for s in unique for k in passive(parse(s))}
    b = {k for m in out.values() for k in m}
    missing = sorted((a | b) - bank.keys(), key=digest)
    if phase == "return":
        save(work / "feedback.json", missing)
        print("return", len(missing))
        return
    add_stream(work, "feedback", missing, bank)
    feedback = Frozen(bank)
    models = readers(weights)
    heads = load(OLD / "switch-model.json")["heads"]
    table = {}
    for s, m in out.items():
        response = readback(parse(s), feedback)
        query, *refs = passive(parse(s))
        r = unit(np.stack([bank[t] for t in refs])) @ unit(bank[query])[0]
        p, _ = pick(bank[s], m, models, bank, heads)
        second = [m[p[k]] if p else None for k in ARMS]
        changes = [
            float(1 - unit(bank[s])[0] @ unit(bank[t])[0]) if t else None
            for t in second
        ]
        table[str(ids[s])] = [response["actor"], float(r[0] - r[1]), second, changes]
    save(work / "returned.json", table)
    save(
        work / "cost.json",
        {
            "unique_keys": [
                len({r[k][j] for r in rows for j in range(min(limit, len(r[k])))})
                for k, limit in [(7, 9), (7, 29), (8, 29)]
            ],
            "runner_keys": len(targets),
            "passive": len(a),
            "second": len(b),
            "returned": len(unique),
            "union_return": len(a | b),
        },
    )
    print(len(table), len(ids))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("first", "return", "deliver"))
    for k in ("work", "weights", "primary", "original"):
        parser.add_argument(k, type=Path)
    run(**vars(parser.parse_args()))
