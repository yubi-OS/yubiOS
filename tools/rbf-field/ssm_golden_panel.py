"""G1–G4 authored holdout, independent of the Q50 archive and Q63 transfers."""

from itertools import combinations, product
from pathlib import Path
from random import Random

import q50_data as prior
from q53_data import HERE, save, sha
from q55_data import batches
from q55_freeze import digest

ROOT = HERE.parents[1] / "papers/data/rbf-field/constants"
VERBS = [
    "visited",
    "diagnosed",
    "recommended",
    "remembered",
    "briefed",
    "reviewed",
    "endorsed",
    "spotted",
    "outsprinted",
    "outscored",
    "outclassed",
    "outlasted",
    "outmaneuvered",
    "outranked",
    "outplayed",
    "quoted",
    "idolized",
    "texted",
    "paged",
    "emailed",
    "messaged",
    "vaccinated",
    "reimbursed",
    "supervised",
]
SEED = 50267
ARCHIVE = "72b1365296b164224bfaf5f54e51dfc0128c7ed7ae6cda8363515e75098f2448"


def design():
    old = (
        set(" ".join(prior.FAMILIES).replace("|", " ").split())
        | set(prior.VERBS)
        | {v for p in prior.MENU + prior.ACTIONS + prior.PAIRS for v in p}
    )
    if old.intersection(VERBS) or len(set(VERBS)) != 24:
        raise ValueError("predicate overlap")
    names = [
        a + b
        for a, b in product(
            ["Alde", "Birro", "Canel", "Davi", "Elvo", "Finno", "Gali", "Huen", "Iver"],
            ["kir", "jas", "lun", "mer", "nod", "pir", "rel", "sav"],
        )
    ]
    rng = Random(SEED)
    rng.shuffle(names)
    if set(names).intersection(
        prior.people()
        + prior.names()
        + prior.roster()
        + prior.previous()
        + prior.order_names()
    ):
        raise ValueError("name overlap")
    for i, v in enumerate(VERBS):
        events = []
        for a, b in combinations(names[3 * i : 3 * i + 3], 2):
            if rng.randrange(2):
                a, b = b, a
            named = []
            ordinal = []
            messages = []
            for u, w in [(a, b), (b, a)]:
                messages.append(f"The record states that {w} was {v} by {u}.")
                for voice, last in product(range(2), repeat=2):
                    left, right = (w, u) if last else (u, w)
                    one, two = ("second", "first") if last else ("first", "second")
                    first = (
                        f"It was {w} who was {v} by {u}"
                        if voice
                        else f"It was {u} who {v} {w}"
                    )
                    second = (
                        f"the {two} entrant was {v} by the {one} entrant"
                        if voice
                        else f"the {one} entrant {v} the {two} entrant"
                    )
                    named.append(
                        f"{left} and {right} were listed in that order. {first}."
                    )
                    ordinal.append(
                        f"After {left} and {right} entered in that order, {second}."
                    )
            events.append(
                {
                    "reference": prior.keys(a, v, b),
                    "cleft": named,
                    "entrant": ordinal,
                    "return": messages,
                }
            )
        yield {"verb": v, "events": events}


def prepare(folder):
    folder = Path(folder)
    rows = list(design())
    texts = [
        t
        for block in rows
        for evt in block["events"]
        for sentences in evt.values()
        for t in sentences
    ]
    if len(texts) != len(set(texts)) or len(texts) != 2736:
        raise ValueError("repeated input")
    save(folder / "panel.json", rows)
    keys = sorted(texts, key=digest)
    batches(folder, "gold", keys)
    receipt = {
        "model": "@cf/baai/bge-m3",
        "pooling": "cls",
        "coordinates": 1024,
        "seed": SEED,
        "rows": len(keys),
        "panel": sha(folder / "panel.json"),
        "keys": digest("\n".join(keys)),
        "q50_zip": ARCHIVE,
    }
    save(folder / "design.json", receipt)
    return receipt
