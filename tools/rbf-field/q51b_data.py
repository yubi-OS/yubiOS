"""Frozen fresh families, no changes to the historical Q51 generator defaults."""

import sys
from pathlib import Path
from random import Random

import q51_data as previous
from q48_data import digest, save
from q51b_model import D

PRED = [
    s.replace("_", " ").split("|")
    for s in (D / "predicates.txt").read_text().splitlines()
]
N = len(PRED)
SPLIT = 224


def names():
    roster = [
        a + b + c
        for a in [
            "Sori",
            "Dena",
            "Pavo",
            "Nili",
            "Luma",
            "Tero",
            "Miko",
            "Runa",
            "Evin",
            "Bavo",
        ]
        for b in ["na", "ki", "lu", "vo", "re", "da", "fi", "ze", "sa", "te"]
        for c in [
            "lan",
            "ter",
            "won",
            "zis",
            "vik",
            "ban",
            "lin",
            "den",
            "nax",
            "ven",
            "mir",
            "par",
        ]
    ]
    Random(51512).shuffle(roster)
    return roster[: 4 * N]


def block(i):
    texts, events, status, ids, y, first, q = previous.block(i, PRED, names, 5151000)
    a, v, b = events[0]
    texts.extend(
        [
            f"No witness said that {a} {v} {b}.",
            f"At noon, {b} was {v}.",
            f"Did anyone see what {a} did to {b}?",
            f"Whether {a} {v} {b} remains unknown.",
        ]
    )
    return texts, events, status, ids, y + [-1] * 4, first, q


def generate(root):
    import coverage_data
    import q50_data
    import readback_data

    old = {
        s
        for pair in previous.PRED
        + q50_data.PAIRS
        + coverage_data.PAIRS
        + readback_data.PAIRS
        for s in pair
    }
    new = {s for pair in PRED for s in pair}
    assert len(new) == 2 * N and not new & old, (new & old, len(new))
    assert not any(
        v == s or v.endswith(" " + s)
        for pair in PRED[SPLIT:]
        for s in pair
        for v in old
    )
    assert not set(names()) & set(
        previous.names()
        + q50_data.people()
        + coverage_data.roster()
        + readback_data.names()
    )
    h = {}
    seen = set()
    for i in range(N):
        texts, _, _, _, _, first, _ = block(i)
        assert len(set(texts)) == 266 and not seen.intersection(texts)
        seen.update(texts)
        save(root / f"{i}.json", texts)
        h[i] = [digest(root / f"{i}.json"), first]
    save(
        root / "manifest.json",
        {
            "blocks": h,
            "predicates": digest(D / "predicates.txt"),
            "split": SPLIT,
            "rows": len(seen),
        },
    )


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
