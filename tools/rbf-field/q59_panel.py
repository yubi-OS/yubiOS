"""Q59 pilot. New focus constructions, screened before embedding.

Run python tools/rbf-field/q59_panel.py q59run . with the historical caches.
The final argument identifies their root. No model scores enter sampling.
"""

import hashlib
import itertools
import json
import random
import sys
from collections import Counter
from pathlib import Path

from nexus_panel import PART, SPELL, signature
from powers_panel import EXTRA
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from turn_panel import CELLS, inventory
from turn_relative_panel import context

SEED = 590427


def sentence(f, voice, position, i):
    k = context(i)
    a, b, v = f["actor"], f["recipient"], f["verb"]
    n = SPELL[f["count"] - 2] if k % 4 >= 2 else f["count"]
    obj = f"{n} {f['item']}"
    if voice == 1:
        verb = "did not " + v if f["negative"] else PAST[v]
        clause = (
            f"{a} who {verb} {obj} to {b}"
            if position == 1
            else f"{b} that {a} {verb} {obj} to"
        )
    else:
        verb = ("not " if f["negative"] else "") + PART[v]
        head, tail = (
            (f"{a} by whom", f"to {b}")
            if position == 1
            else (f"{b} to whom", f"by {a}")
        )
        clause = f"{head} {obj} were {verb} {tail}"
    return f"{EXTRA[k // 4].capitalize()}, it was {clause}."


def generate(omit, previous):
    # The previous panel used four disjoint perfect matchings. Use the
    # complementary edges to keep people balanced and change their partners.
    rng = random.Random(SEED)
    pairs = []
    for _ in range(4):
        for right in itertools.permutations(rng.sample(PEOPLE[8:], 8)):
            deck = [tuple(sorted(p)) for p in zip(PEOPLE[:8], right, strict=True)]
            if not set(deck).intersection(previous) and not set(deck).intersection(
                pairs
            ):
                rng.shuffle(deck)
                pairs.extend(deck)
                break
        else:
            raise ValueError("matching exhausted")
    for _ in range(256):
        fields = [
            list(xs) * (32 // len(xs)) + rng.sample(xs, 32 % len(xs))
            for xs in (list(PAST), ITEMS, NUMBERS)
        ]
        decks = [Counter(d) for d in fields]
        triples = []
        for pair in pairs:
            free = [
                values
                for values in itertools.product(*decks)
                if (*pair, *values) not in omit
            ]
            if not free:
                break
            triples.append(rng.choice(free))
            for deck, value in zip(decks, triples[-1], strict=True):
                deck[value] -= 1
                if not deck[value]:
                    del deck[value]
        if len(triples) == 32:
            break
    else:
        raise ValueError("no balanced fresh set")
    rows = []
    for i, ((a, b), (verb, item, count)) in enumerate(zip(pairs, triples, strict=True)):
        for role, voice, position in CELLS:
            f = {
                "actor": a if role == 1 else b,
                "recipient": b if role == 1 else a,
                "verb": verb,
                "item": item,
                "count": count,
                "negative": bool(context(i) % 2),
            }
            rows.append(
                {
                    "id": f"q59-{len(rows):03d}",
                    "group": f"{a}/{b}",
                    "role": role,
                    "voice": voice,
                    "position": position,
                    "text": sentence(f, voice, position, i),
                    "gold": f,
                }
            )
    check(rows)
    return rows


def check(rows):
    if (
        len(rows) != 256
        or len({r["group"] for r in rows}) != 32
        or len({r["text"] for r in rows}) != 256
    ):
        raise ValueError("incomplete panel")
    for j, r in enumerate(rows):
        i = j // 8
        role, v, p = CELLS[j % 8]
        f, s = r["gold"], r["text"]
        a, b = f["actor"], f["recipient"]
        if (
            r["id"] != f"q59-{j:03d}"
            or r["group"] != "/".join(sorted((a, b)))
            or (r["role"], r["voice"], r["position"]) != (role, v, p)
            or signature(rows[i * 8]["gold"]) != signature(f)
            or (a < b) != (role == 1)
            or (s.index(a) < s.index(b)) != (p == 1)
            or (" were " in s) != (v == -1)
            or (" not " in s) != f["negative"]
            or f["negative"] != bool(context(i) % 2)
            or sentence(f, v, p, i) != s
        ):
            raise ValueError("transfer drift")


def build(folder, cache):
    from q55b_generate import parse

    old = inventory(cache)
    previous = set()
    for name in ("turnrun", "nextturn"):
        root = cache / name
        for row in json.loads((root / "panel.json").read_text()):
            old.add(row["text"], row["gold"])
            if name == "nextturn":
                previous.add(signature(row["gold"])[:2])
        for key in ("proposals", "picks"):
            for rec in json.loads((root / (key + ".json")).read_text()).values():
                for opt in rec.get("reread", rec)["options"]:
                    old.add(opt["text"], opt["frame"])
        for tag in ("source", "feedback", "mirror", "return", "cycle", "relative"):
            for path in root.glob(tag + "[0-9]*.json"):
                for text in json.loads(path.read_text()):
                    old.add(text, parse(text))
    rows = generate(old.keys, previous)
    overlap = old.overlap(rows)
    if any(overlap.values()) or any(parse(r["text"]) is not None for r in rows):
        raise ValueError("historical or caption overlap")
    data = (json.dumps(rows, separators=(",", ":")) + "\n").encode()
    audit = {
        "rows": len(rows),
        "blocks": 32,
        "seed": SEED,
        "sha256": hashlib.sha256(data).hexdigest(),
        "keys": len(old.keys),
        "texts": len(old.text),
        "overlap": overlap,
        "literal_captions": 0,
        "previous_panel_pair_overlap": len(
            previous.intersection(signature(r["gold"])[:2] for r in rows)
        ),
        "negative_blocks": sum(r["gold"]["negative"] for r in rows[::8]),
        "marginal_blocks": {
            key: Counter(r["gold"][key] for r in rows[::8])
            for key in ("verb", "item", "count")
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
