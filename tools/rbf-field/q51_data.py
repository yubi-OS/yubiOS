"""Locked generator. Only the evaluator gets roles, status and diagnostic pair indices."""

import sys
from itertools import combinations, product
from pathlib import Path
from random import Random

from axis_data import clause
from q48_data import digest, save
from q50_data import keys
from q51_model import D

PRED = [
    s.replace("_", " ").split("|")
    for s in (D / "predicates.txt").read_text().splitlines()
]
N = len(PRED)


def names():
    p = [
        a + b + c
        for a, b, c in product(
            ["Tavi", "Yuno", "Vela", "Riso", "Zena", "Kavo", "Xela", "Huno"],
            ["la", "ri", "fe", "mi", "va", "no", "da", "se", "ku", "ti"],
            [
                "mon",
                "rin",
                "san",
                "dor",
                "til",
                "van",
                "bel",
                "zen",
                "hir",
                "kel",
                "win",
                "fay",
            ],
        )
    ]
    Random(51345).shuffle(p)
    return p[: 4 * N]


def block(i, PRED=PRED, names=names, seed=514000):
    rng = Random(seed + i)
    v, w = PRED[i]
    people = names()[4 * i : 4 * i + 4]
    pairs = list(combinations(people, 2))
    rng.shuffle(pairs)
    events = [(a, v, b) for p in pairs for a, b in (p, p[::-1])]
    status = ["yes"] * 3 + ["unknown", "conflict", "missing"]
    rng.shuffle(status)
    vis = [j for j in range(6) if status[j] != "missing"]
    rng.shuffle(vis)
    ids = []
    bank = []
    returns = []
    symmetric = []
    for j in vis:
        t = j * 2 + rng.randrange(2)
        a, _, b = events[t]
        bank.extend(keys(a, w, b))
        for u in [t, t ^ 1]:
            a, _, b = events[u]
            ids.append(u)
            returns.append(f"Report — {b} was {v} by {a}.")
            symmetric.append(f"Report — {a} and {b} met.")
    queries = []
    for t, (a, _, b) in enumerate(events):
        for opening, voice, last in product(
            ["By sunset, ", "The paper reports that "], range(2), range(2)
        ):
            queries.append(
                (opening + clause(a, b, v, voice, last, False), t, opening, voice, last)
            )
    rng.shuffle(queries)
    first = [
        rng.choice([j for j, q in enumerate(queries) if q[1] == t]) for t in range(12)
    ]
    rng.shuffle(first)
    a, _, b = events[0]
    other = [
        f"It is false that {a} {v} {b}.",
        f"{b} was {v}.",
        f"Did {a} really do that to {b}?",
        f"Nobody confirmed whether {a} {v} {b}.",
    ]
    extra = []
    for variant in ["transfer", "names", "second", "oneway"]:
        chosen = (
            first
            if variant != "oneway"
            else [
                next(j for j in first if queries[j][1] == t)
                for t in [2 * h + rng.randrange(2) for h in range(6)]
            ]
        )
        for j in chosen:
            _, t, opening, voice, last = queries[j]
            a, _, b = events[t]
            l, r = (b, a) if last else (a, b)
            actor, patient = (
                ("the second delegate", "the first delegate")
                if last
                else ("the first delegate", "the second delegate")
            )
            tail = (
                f"{patient} was {v} by {actor}" if voice else f"{actor} {v} {patient}"
            )
            text = {
                "transfer": f"On the register, {l} stood above {r}. Of these two delegates, {tail}.",
                "names": opening + clause(a, b, v, voice, last, True),
                "second": "The afternoon minutes say that "
                + clause(a, b, v, 1 - voice, 1 - last, False),
                "oneway": "At the session, " + clause(a, b, v, voice, last, False),
            }[variant]
            extra.append((text, t))
    texts = (
        bank
        + [q[0] for q in queries]
        + other
        + [s for s, t in extra]
        + returns
        + symmetric
    )
    y = [q[1] for q in queries] + [-1] * 4 + [t for s, t in extra]
    assert len(texts) == len(set(texts)) == 262
    return texts, events, status, ids, y, first, queries


def generate(root):
    import coverage_data as c
    import q50_data as q
    import readback_data as r

    previous = {v for pair in q.PAIRS + c.PAIRS + r.PAIRS for v in pair}
    new = {v for pair in PRED for v in pair}
    assert len(new) == 2 * N and not new & previous
    assert len(set(names())) == 4 * N and not set(names()) & set(
        q.people() + c.roster() + r.names()
    )
    seen = set()
    h = {}
    for i in range(N):
        texts, _, _, _, _, first, _ = block(i)
        assert not seen.intersection(texts)
        seen.update(texts)
        save(root / f"{i}.json", texts)
        h[i] = [digest(root / f"{i}.json"), first]
    save(
        root / "manifest.json",
        {
            "rows": len(seen),
            "blocks": h,
            "assets": {
                k: digest(root / k)
                for k in [
                    "model.json",
                    "means.npy",
                    "extra.json",
                    "extra.f32",
                    "bridge.json",
                    "bridge.f32",
                ]
            },
            "predicates": digest(D / "predicates.txt"),
        },
    )


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
