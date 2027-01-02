"""Frozen-model transfer challenge. Generate without reading any current scores.

Rows 0..255 keep Powers syntax. Rows 256..511 test new combinations of
familiar language. Every group crosses role, voice and actor position in
that order. Vocabulary and people recur, but unordered event keys cannot.
"""

import hashlib
import itertools
import json
import random
import sys
from collections import Counter
from pathlib import Path

from nexus_panel import PART, SPELL, history, render, signature
from powers_panel import EXTRA
from powers_panel import check as check_cube
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE

SEED = 271229
CELLS = tuple(itertools.product((1, -1), repeat=3))


def wording(g, voice, position, i, held):
    spelled, when = bool((i // 2) % 2), EXTRA[i // 4]
    if not held:
        return render(
            g,
            0,
            spelled,
            when,
            "factor",
            "active" if voice == 1 else "passive",
            "actor_first" if position == 1 else "recipient_first",
        )
    a, b, v = g["actor"], g["recipient"], g["verb"]
    n = SPELL[g["count"] - 2] if spelled else g["count"]
    obj = f"{n} {g['item']}"
    if voice == 1:
        active = "did not " + v if g["negative"] else PAST[v]
        if position == 1:
            return f"{when.capitalize()}, {a} {active} {b} {obj}."
        return f"{when.capitalize()}, {b} was the person to whom {a} {active} {obj}."
    # Both passives embed the transfer under an affirmative matrix clause.
    # Negation, if present, belongs only to the transfer.
    passive = ("not " if g["negative"] else "") + PART[v]
    tail = f"by {a} to {b}" if position == 1 else f"to {b} by {a}"
    return f"The note confirms that {when}, {obj} were {passive} {tail}."


def generate(omit):
    rng = random.Random(SEED)
    left, right = list(PEOPLE[:8]), list(PEOPLE[8:])
    rng.shuffle(left)
    rng.shuffle(right)
    decks = [
        Counter(
            list(fields) * (32 // len(fields))
            + rng.sample(list(fields), 32 % len(fields))
        )
        for fields in (PAST, ITEMS, NUMBERS)
    ]
    rows = []
    for held in (False, True):
        # Four disjoint perfect matchings in each split, then shuffle units.
        pairs = [
            tuple(sorted((a, right[(j + k + 4 * held) % 8])))
            for j, a in enumerate(left)
            for k in range(4)
        ]
        rng.shuffle(pairs)
        # Match the splits' predicate, item and count marginals, selecting
        # independent triples subject to all prior signature exclusions.
        for _ in range(256):
            remaining = [d.copy() for d in decks]
            chosen = []
            for a, b in pairs:
                choices = [
                    t for t in itertools.product(*remaining) if (a, b, *t) not in omit
                ]
                if not choices:
                    break
                triple = rng.choice(choices)
                chosen.append(triple)
                for deck, value in zip(remaining, triple, strict=True):
                    deck[value] -= 1
                    if not deck[value]:
                        del deck[value]
            if len(chosen) == 32:
                break
        else:
            raise ValueError("could not fill balanced inventory")
        for i, ((a, b), (verb, item, n)) in enumerate(zip(pairs, chosen, strict=True)):
            for role, voice, position in CELLS:
                gold = {
                    "actor": a if role == 1 else b,
                    "recipient": b if role == 1 else a,
                    "verb": verb,
                    "item": item,
                    "count": n,
                    "negative": bool(i % 2),
                }
                rows.append(
                    {
                        "id": f"turn-{len(rows):03d}",
                        "group": f"{a}/{b}",
                        "role": role,
                        "voice": voice,
                        "position": position,
                        "text": wording(gold, voice, position, i, held),
                        "gold": gold,
                    }
                )
    check(rows)
    return rows


def check(rows):
    check_cube(rows)
    if (
        len({r["group"] for r in rows}) != 64
        or len({signature(r["gold"]) for r in rows}) != 64
    ):
        raise ValueError("repeated group or event")
    for j, r in enumerate(rows):
        g = r["gold"]
        i = j // 8 % 32
        if (
            r["id"] != f"turn-{j:03d}"
            or r["group"] != "/".join(signature(g)[:2])
            or g["negative"] != bool(i % 2)
            or r["text"] != wording(g, r["voice"], r["position"], i, j >= 256)
        ):
            raise ValueError("changed reading")


def inventory(cache):
    from q55b_generate import parse

    old, _ = history(cache)
    for folder in ("nx", "powrun"):
        root = cache / folder
        for r in json.loads((root / "panel.json").read_text()):
            old.add(r["text"], r["gold"])
        for name in ("proposals", "picks"):
            for group in json.loads((root / (name + ".json")).read_text()).values():
                for o in group.get("reread", group)["options"]:
                    old.add(o["text"], o["frame"])
        for tag in ("source", "mirror", "feedback", "return", "cycle"):
            for f in root.glob(tag + "[0-9]*.json"):
                for text in json.loads(f.read_text()):
                    old.add(text, parse(text))
    return old


def build(folder, cache):
    old = inventory(cache)
    rows = generate(old.keys)
    overlap = old.overlap(rows)
    if any(overlap.values()):
        raise ValueError(overlap)
    data = (json.dumps(rows, separators=(",", ":")) + "\n").encode()
    audit = {
        "rows": 512,
        "blocks": 64,
        "seed": SEED,
        "sha256": hashlib.sha256(data).hexdigest(),
        "keys": len(old.keys),
        "texts": len(old.text),
        "overlap": overlap,
        "split_rows": {"original": [0, 255], "held_wording": [256, 511]},
        "groups_per_split": 32,
        "negative_groups_per_split": 16,
        "marginals_per_split": {
            k: Counter(r["gold"][k] for r in rows[:256:8])
            for k in ("verb", "item", "count")
        },
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "panel.json").write_bytes(data)
    (folder / "audit.json").write_text(
        json.dumps(audit, sort_keys=True, indent=2) + "\n"
    )
    print(audit)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
