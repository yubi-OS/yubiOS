"""Independent held-out wording inventories. Only evaluation receives the gold fields."""

import sys
from itertools import combinations, product
from pathlib import Path
from random import Random

from q48_data import digest, save
from q50_data import keys
from q52_model import D
from q52_replication import clause as independent

PRED = [s.split("|") for s in (D / "predicates.txt").read_text().splitlines()]
N = len(PRED)
SPLIT = 96


def primary(a, b, v, voice, last, kind, style):
    left, right = (b, a) if last else (a, b)
    intro = (
        "Late that night, " if style else "The bulletin states that "
    ) + f"{left} and {right} met, and "
    if kind == "transfer":
        intro = f"On the list, {left} occupied slot one and {right} occupied slot two. Later, "
        terms = ("the occupant of slot one", "the occupant of slot two")
    elif kind == "names":
        terms = (left, right)
    else:
        terms = ("the former", "the latter")
    agent, patient = terms[::-1] if last else terms
    return intro + (
        f"{patient} was {v} by {agent}." if voice else f"{agent} {v} {patient}."
    )


def roster():
    names = [
        a + b + c
        for a, b, c in product(
            [
                "Vani",
                "Kale",
                "Feni",
                "Tula",
                "Yani",
                "Noma",
                "Lira",
                "Bena",
                "Senu",
                "Loti",
            ],
            ["zu", "no", "bi", "wa", "mi", "fo", "ta", "la"],
            ["dir", "lun", "taf", "lor", "ryn", "vir", "pan", "len", "wen", "tas"],
        )
    ]
    Random(528511).shuffle(names)
    return names


def block(i):
    rng = Random(527100 + i)
    render = primary if i < SPLIT else independent
    verb, key = PRED[i]
    people = roster()[4 * i : 4 * i + 4]
    pairs = list(combinations(people, 2))
    rng.shuffle(pairs)
    state = ["yes"] * 3 + ["unknown", "conflict", "missing"]
    rng.shuffle(state)
    ev = [(a, verb, b) for pair in pairs for a, b in [pair, pair[::-1]]]
    visible = [j for j in range(6) if state[j] != "missing"]
    rng.shuffle(visible)
    ids = []
    bank = []
    returns = []
    for j in visible:
        idx = 2 * j + rng.randrange(2)
        a, _, b = ev[idx]
        bank.extend(keys(a, key, b))
        for t in [idx, idx ^ 1]:
            ids.append(t)
            a, v, b = ev[t]
            returns.append(f"Report — {b} was {v} by {a}.")
    # Same voice, order and style across the three constructions of a claim.
    # Opposite roles on the diagnostic pairs retain exactly the same roster.
    settings = []
    for j in range(6):
        voice, last, style = [rng.randrange(2) for _ in range(3)]
        settings.extend([(voice, last, style), (voice, 1 - last, style)])
    probes = []
    for kind in ["former", "names", "transfer", "voice"]:
        for t, (a, v, b) in enumerate(ev):
            voice, last, style = settings[t]
            if kind == "voice":
                voice = 1 - voice
            s = render(
                a, b, v, voice, last, "former" if kind == "voice" else kind, style
            )
            probes.append((s, t, kind, voice, last))
    for j in range(6):
        t = 2 * j + rng.randrange(2)
        a, v, b = ev[t]
        voice, last, style = [rng.randrange(2) for _ in range(3)]
        text = render(a, b, v, voice, last, "former", style)
        probes.append(
            ("An unsigned note reads, “" + text + "”", t, "oneway", voice, last)
        )
    a, v, b = ev[0]
    for text in [
        f"It is false that {a} {v} {b}.",
        f"{b} was {v}.",
        f"Did {a} really do that to {b}?",
        f"No one confirmed whether {a} {v} {b}.",
    ]:
        probes.append((text, -1, "control", 0, 0))
    rng.shuffle(probes)
    pools = {}
    for name in ["former", "names", "transfer", "voice", "oneway"]:
        pools[name] = [j for j, p in enumerate(probes) if p[2] in (name, "control")]
    # Three entire reciprocal pairs per construction, independent of status.
    choose = set(rng.sample(range(6), 3))
    pools["mixed"] = [
        j
        for j, p in enumerate(probes)
        if p[2] == "control" or p[2] == ("former" if p[1] // 2 in choose else "names")
    ]
    # Scoring never receives the construction labels. Pools specify acquisition only.
    texts = bank + [p[0] for p in probes] + returns
    assert len(texts) == len(set(texts)) == 168
    return texts, pools, ev, state, ids, probes


def generate(root):
    import coverage_data
    import q50_data
    import q51_data
    import q51b_data
    import readback_data

    previous = {
        s
        for pair in q51_data.PRED
        + q51b_data.PRED
        + q50_data.PAIRS
        + coverage_data.PAIRS
        + readback_data.PAIRS
        for s in pair
    }
    now = {s for pair in PRED for s in pair}
    assert N == 2 * SPLIT and len(now) == 2 * N and not previous & now
    assert not set(roster()) & set(
        q51_data.names()
        + q51b_data.names()
        + q50_data.people()
        + coverage_data.roster()
        + readback_data.names()
    )
    h = {}
    seen = set()
    for i in range(N):
        texts, pools, *_ = block(i)
        assert not seen.intersection(texts)
        seen.update(texts)
        save(root / f"{i}.json", texts)
        h[i] = [digest(root / f"{i}.json"), pools]
    for i in range(0, N, 2):
        save(root / f"pair{i}.json", block(i)[0] + block(i + 1)[0])
    save(
        root / "manifest.json",
        {"predicates": digest(D / "predicates.txt"), "blocks": h, "rows": len(seen)},
    )


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
