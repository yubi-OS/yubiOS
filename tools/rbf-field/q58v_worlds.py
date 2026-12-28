"""Fresh Q58 source validation. The panel and truth tables import no SSM code."""

import argparse
import hashlib
import itertools
import json
import math
import random
from collections import Counter, defaultdict
from functools import reduce
from operator import or_
from pathlib import Path
from typing import NamedTuple

SEED = 795813
WORDS = (
    ("send", "sent", "sent", "shipment"),
    ("mail", "mailed", "mailed", "mailing"),
    ("give", "gave", "given", "gift"),
    ("sell", "sold", "sold", "sale"),
    ("lend", "lent", "lent", "loan"),
)
ITEMS = ("tassels", "scarves", "kites", "trays", "pulleys", "baskets")
DAYS = ("Wednesday", "Sunday", "Thursday", "Monday", "Tuesday", "Saturday", "Friday")


class Fact(NamedTuple):
    # Slot bits are 1 for South and 2 for afternoon. Hide bits by disjunction.
    slot: int = 0
    direction: int = 0
    value: int = 2
    denied: bool = False
    hide: int = 0

    def slots(self):
        return [j for j in range(4) if (j ^ self.slot) & ~self.hide == 0]


# Each of the 8 directed totals has four states: zero, one item, a block-specific
# larger count, or any other positive count. No other value is queried. The bit
# at position w represents the entire world with base-four encoding w.
ALL = (1 << (4**8)) - 1


def column(coord, value):
    width = 4**coord
    repeats = ALL // ((1 << (4 * width)) - 1)
    return repeats * ((1 << width) - 1) << (value * width)


EQ = [[column(c, v) for v in range(4)] for c in range(8)]


def witness(f):
    sign = ALL if f.denied else 0
    return {s: EQ[2 * s + f.direction][f.value] ^ sign for s in f.slots()}


def reference(facts, limits, questions):
    """Intersect feasible worlds, then evaluate every joint positive witness."""
    masks = [witness(f) for f in facts]
    worlds = ALL
    for s in limits:
        worlds &= EQ[2 * s][0] | EQ[2 * s + 1][0]
    for choices in masks:
        worlds &= reduce(or_, choices.values())
    calls = []
    for q in questions:
        yes = worlds & reduce(or_, witness(q).values())
        calls.append(
            "inconsistent"
            if not worlds
            else "supported"
            if yes == worlds
            else "contradicted"
            if not yes
            else "unknown"
        )
    positive = [i for i, f in enumerate(facts) if not f.denied and f.value]
    relations = {}
    unit = 0
    for i, j in itertools.combinations(positive, 2):
        same = different = different_integer = False
        for (s, a), (t, b) in itertools.product(masks[i].items(), masks[j].items()):
            if not worlds & a & b:
                continue
            if s != t or facts[i].direction != facts[j].direction:
                different = different_integer = True
            else:
                same = True
                if s not in limits:
                    different = True
                    if facts[i].value > 1:
                        different_integer = True
        unit += same and different and not different_integer
        relations[i, j] = (
            "inconsistent"
            if not worlds
            else "ambiguous"
            if same and different
            else "same"
            if same
            else "distinct"
        )
    return calls, relations, unit


def scenarios():
    # All fields are supplied in the intact version. Only the marked scope
    # fields are withheld in the paired observation, before rendering.
    a, b, c = Fact(hide=3), Fact(hide=1), Fact(hide=2)
    back = Fact(direction=1)
    unit = Fact(value=1)
    z = [Fact(s, value=0) for s in range(4)]
    yield "echo", [a, b, c], [0]
    yield "separate", [a, Fact(1, value=1, hide=1), c, z[2], z[3]], [0, 1]
    yield "pinned", [a, b, c, z[1], z[2], z[3]], [0]
    yield "pinned_open", [a, b, c, z[1], z[2], z[3]], []
    yield "reciprocal", [a, b, back, back._replace(hide=2)], []
    yield "collision", [a, b, back, back._replace(hide=2)], [0]
    yield "escape", [a, b, back, z[1]], [0, 2]
    yield "denial", [a, b, Fact(1, denied=True), z[2], z[3]], [0]
    yield "not_zero", [a, b, Fact(value=0, denied=True), z[1]._replace(hide=2)], [0]
    yield "unit_open", [unit, unit, Fact(1, 1, hide=3)], []
    yield "unit_bound", [unit, unit, Fact(1, 1, hide=3)], [0]
    yield "denied_total", [a, b, Fact(denied=True), z[2]], [0, 1]
    yield "two_sites", [a, b, Fact(1, 1, hide=1), Fact(1, 1, hide=3)], [0, 1]
    yield "two_shifts", [a, c, Fact(2, 1, hide=2), Fact(2, 1, hide=3)], [0, 2]
    yield "partial_overlap", [a, Fact(1, hide=2), Fact(2, hide=1), Fact(3)], [3]
    yield "bridge", [Fact(), Fact(1), b], [0, 1]
    yield "over_budget", [a] * 5, [0]


def bundle(block, name, facts, limits, masked):
    rng = random.Random(f"{SEED}-{block}-{name}")
    tag = chr(97 + block)
    x, y = "Unava" + tag, "Valen" + tag
    day, item = rng.choice(DAYS), rng.choice(ITEMS)
    if any(f.value == 1 for f in facts):
        item = rng.choice(("fish", "sheep", "aircraft", "deer"))
    if rng.randrange(2):
        x, y = y, x
    base, past, part, noun = rng.choice(WORDS)
    pivot = block % 4

    def clock(f):
        shift = (
            "morning or afternoon"
            if f.hide & 2
            else ("afternoon" if f.slot & 2 else "morning")
        )
        site = "" if f.hide & 1 else (" at South" if f.slot & 1 else " at North")
        return f"{day} {shift}{site}"

    def report(f):
        a, b = (y, x) if f.direction else (x, y)
        n = (0, 1, 17 + block)[f.value]
        if rng.randrange(2) and n != 1:
            prefix = "It is false that exactly" if f.denied else "Exactly"
            return f"{prefix} {n} {item} were {part} to {b} by {a} on {clock(f)}."
        action = "did not " + base if f.denied else past
        return f"On {clock(f)}, {a} {action} exactly {n} {item} to {b}."

    def bound(s, kind):
        return f"Fewer than two {noun}s of {item} between {y} and {x} {kind} on {clock(Fact(s))}."

    limits = [s ^ pivot for s in limits]
    fs = [f._replace(slot=f.slot ^ pivot, hide=f.hide if masked else 0) for f in facts]
    rows = [(report(f), f) for f in fs]
    rows.extend((bound(s, "occurred"), None) for s in limits)
    rows += [
        (bound(pivot, "were planned"), None),
        ('"' + bound(pivot, "occurred") + '"', None),
        ('"' + report(Fact(pivot, 1, denied=True)) + '"', None),
        (report(Fact(pivot, 1)).replace(item, "lamps"), None),
    ]
    rng.shuffle(rows)
    questions = [Fact(pivot, d) for d in (0, 1)]
    return {
        "block": block,
        "scenario": name,
        "mask": masked,
        "lines": [line for line, _ in rows],
        "facts": [f for _, f in rows if f],
        "positions": [i for i, (_, f) in enumerate(rows) if f],
        "limits": limits,
        "targets": questions,
        "queries": [report(q) for q in questions],
    }


def panel():
    for block, (name, facts, limits), masked in itertools.product(
        range(24), scenarios(), (False, True)
    ):
        yield bundle(block, name, facts, limits, masked)


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def expected(row):
    return reference(row["facts"], row["limits"], row["targets"])
