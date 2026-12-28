"""Q59 matched polarity. The only within-pair edit inserts 'not'.

Generate with python -B tools/rbf-field/q59m_panel.py q59full . in the
historical cache workspace. The first sixteen blocks use past perfect, the
rest present perfect relative clauses. Polarity modifies the transfer only.
"""

import hashlib
import itertools
import json
import random
import sys
from collections import Counter
from pathlib import Path

from nexus_panel import PART, SPELL, signature
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from turn_panel import CELLS, inventory
from turn_relative_panel import context

SEED = 591503
TIMES = (
    "since the market opened",
    "since the last rehearsal",
    "since the snow stopped",
    "since the bell rang",
    "since the library reopened",
    "since the last meeting",
    "since the parade ended",
    "since the lights came on",
)


def sentence(f, voice, position, i):
    k = context(i)
    a, b, v = f["actor"], f["recipient"], PART[f["verb"]]
    n = SPELL[f["count"] - 2] if k % 4 >= 2 else f["count"]
    obj = f"{n} {f['item']}"
    neg = " not" if f["negative"] else ""
    when = TIMES[k // 4]
    if i < 16:
        if voice == 1:
            base = f"{a} had{neg} {v} {obj}"
            clause = f"{base} to {b}" if position == 1 else f"To {b}, {base}"
        else:
            tail = f"by {a} to {b}" if position == 1 else f"to {b} by {a}"
            clause = f"{str(n).capitalize()} {f['item']} had{neg} been {v} {tail}"
    elif voice == 1:
        base = f"has{neg} {v} {obj}"
        clause = (
            f"{a} is the person who {base} to {b}"
            if position == 1
            else f"{b} is the person to whom {a} {base}"
        )
    else:
        base = f"{obj} have{neg} been {v}"
        clause = (
            f"{a} is the person by whom {base} to {b}"
            if position == 1
            else f"{b} is the person to whom {base} by {a}"
        )
    return f"{clause} {when}."


def generate(omit, previous):
    # The Q59 pilot used four disjoint perfect matchings. Use the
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
    # Reuse the same verb, item, count, spelling and clock in both
    # constructions, with distinct names and disjoint event signatures.
    for _ in range(256):
        fields = [
            list(xs) * (16 // len(xs)) + rng.sample(xs, 16 % len(xs))
            for xs in (list(PAST), ITEMS, NUMBERS)
        ]
        decks = [Counter(d) for d in fields]
        triples = []
        for pair, other in zip(pairs[:16], pairs[16:], strict=True):
            free = [
                values
                for values in itertools.product(*decks)
                if (*pair, *values) not in omit and (*other, *values) not in omit
            ]
            if not free:
                break
            triples.append(rng.choice(free))
            for deck, value in zip(decks, triples[-1], strict=True):
                deck[value] -= 1
                if not deck[value]:
                    del deck[value]
        if len(triples) == 16:
            triples *= 2
            break
    else:
        raise ValueError("no matched fresh set")
    rows = []
    for i, ((a, b), (verb, item, count)) in enumerate(zip(pairs, triples, strict=True)):
        for negative, (role, voice, position) in itertools.product(
            (False, True), CELLS
        ):
            f = {
                "actor": a if role == 1 else b,
                "recipient": b if role == 1 else a,
                "verb": verb,
                "item": item,
                "count": count,
                "negative": negative,
            }
            rows.append(
                {
                    "id": f"q59m-{len(rows):03d}",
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
        len(rows) != 512
        or len({r["group"] for r in rows}) != 32
        or len({r["text"] for r in rows}) != 512
    ):
        raise ValueError("incomplete panel")
    for j, r in enumerate(rows):
        i = j // 16
        role, v, p = CELLS[j % 8]
        f, s = r["gold"], r["text"]
        a, b = f["actor"], f["recipient"]
        if (
            r["id"] != f"q59m-{j:03d}"
            or r["group"] != "/".join(sorted((a, b)))
            or (r["role"], r["voice"], r["position"]) != (role, v, p)
            or signature(rows[i * 16]["gold"]) != signature(f)
            or (a < b) != (role == 1)
            or (s.index(a) < s.index(b)) != (p == 1)
            or (" been " in s) != (v == -1)
            or (" not " in s) != f["negative"]
            or f["negative"] != bool((j // 8) % 2)
            or sentence(f, v, p, i) != s
        ):
            raise ValueError("transfer drift")
        if j >= 256 and signature(rows[j - 256]["gold"])[2:] != signature(f)[2:]:
            raise ValueError("unmatched families")
        if f["negative"] and s.replace(" not ", " ", 1) != rows[j - 8]["text"]:
            raise ValueError("changed more than polarity")


def build(folder, cache):
    from q55b_generate import parse

    old = inventory(cache)
    previous = set()
    for name in ("turnrun", "nextturn", "q59run"):
        root = cache / name
        for row in json.loads((root / "panel.json").read_text()):
            old.add(row["text"], row["gold"])
            if name == "q59run":
                previous.add(signature(row["gold"])[:2])
        for rec in json.loads((root / "selected.json").read_text()).values():
            for text in rec.values():
                old.add(text, parse(text))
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
        "negative_rows": sum(r["gold"]["negative"] for r in rows),
        "matched_pairs": 256,
        "family_ranges_inclusive": {
            "past_perfect": [0, 255],
            "focused_relative": [256, 511],
        },
        "marginal_blocks_per_family": {
            key: Counter(r["gold"][key] for r in rows[:256:16])
            for key in ("verb", "item", "count")
        },
        "marginal_blocks": {
            key: Counter(r["gold"][key] for r in rows[::16])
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
