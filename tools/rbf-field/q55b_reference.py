"""Correct passive inflection and broaden training contexts. Q55a remains immutable."""

import itertools
import random
import sys
from pathlib import Path

from q53_data import HERE, load
from q55_data import batches, panels
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE, challenge, reference, render
from q55_variants import WORDS, examples

PART = {**PAST, "give": "given", "show": "shown"}


def proper(t):
    for v in ("give", "show"):
        for prefix in ("were ", "were not ", "weren't "):
            t = t.replace(
                " " + prefix + PAST[v] + " to ", " " + prefix + PART[v] + " to "
            )
    return t


def canonical(row):
    return proper(render(row))


def corrected():
    return [{**r, "text": canonical(r)} for r in challenge()]


def training():
    core = {canonical(r): r for r in reference()}
    core.update({proper(s): f for s, f in examples().items()})
    rng = random.Random(55008)
    for group in (PEOPLE[:8], PEOPLE[8:]):
        for a, b in itertools.permutations(group, 2):
            for j in range(16):
                v = rng.choice(tuple(PAST))
                n = rng.choice(NUMBERS)
                item = rng.choice(ITEMS)
                neg = bool(j % 2)
                number = rng.choice((str(n), WORDS[n - 2]))
                obj = f"{number} {item}"
                verb = "didn't " + v if neg else PAST[v]
                action = f"{a} {PAST[v]} {b} {obj}"
                auxiliary = "was never" if neg else "was"
                phrases = [
                    f"{b} {auxiliary} {PART[v]} {obj} by {a}.",
                    f"{b} was {'not ' if neg else ''}{PART[v]} {obj} by {a} yesterday.",
                    f"{a} {verb} {b} {obj}.",
                    f"The claim that {action} is {'false' if neg else 'true'}.",
                    f"It is {'not ' if neg else ''}true that {action}.",
                    f"Did {a} {v} {obj} to {b}? {'No' if neg else 'Yes'}.",
                    f"On Monday, {a} {'never ' + PAST[v] if neg else PAST[v]} {obj} to {b}.",
                    f"{obj.capitalize()} {'were not' if neg else 'were'} {PART[v]} to {b} by {a}.",
                ]
                core[phrases[j // 2]] = {
                    "actor": a,
                    "recipient": b,
                    "count": n,
                    "negative": neg,
                    "item": item,
                    "verb": v,
                    "voice": "passive" if j // 2 in (0, 1, 7) else "active",
                }
    return core


def blind():
    data = load(HERE / "q55b_blind.json")
    assert len(data) == 80 and len({r["text"] for r in data}) == 80
    for r in data:
        assert (r["actor"] in PEOPLE[:8]) != (r["recipient"] in PEOPLE[:8])
        assert r["verb"] in PAST and r["item"] in ITEMS and r["count"] in NUMBERS
    return data


def pending_ref():
    original = {render(r) for r in reference()} | set(examples())
    return sorted(set(training()) - original)


def pending_test():
    primary = corrected() + blind()
    a, b, _c = panels()
    past = {r["text"] for r in a + b}
    fresh = {r["text"] for r in blind()}
    if fresh & past:
        raise ValueError("duplicate in historical challenge")
    assert not ({r["text"] for r in primary} & set(training()))
    return sorted({r["text"] for r in primary} - past)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    if sys.argv[2] == "ref":
        batches(root, "wide", pending_ref())
    else:
        batches(root, "fresh", pending_test())
