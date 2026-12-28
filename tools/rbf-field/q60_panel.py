"""Q60 paired transfers with a separately signed, unrelated background assertion.

Generate with python -B tools/rbf-field/q60_panel.py q60run . in the
historical cache workspace. Unrelated context is constant within a block.
Only one insertion changes the polarity of the exact transfer total.
"""

import hashlib
import itertools
import json
import random
import sys
from collections import Counter
from pathlib import Path

from nexus_panel import PART, SPELL, signature
from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55_freeze import digest
from turn_panel import CELLS, inventory

SEED = 600731
ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q60"


def sentence(f, voice, position, i):
    a, b, v = f["actor"], f["recipient"], f["verb"]
    n = SPELL[f["count"] - 2] if i % 2 else f["count"]
    obj = f"{n} {f['item']}"
    neg = " not" if f["negative"] else ""
    bg = " not" if (i // 8) % 2 else ""
    past = i < 16
    if voice == 1:
        phrase = f"did{neg} {v}" if past else f"has{neg} {PART[v]}"
        clause = f"{a} {phrase} {obj}"
        clause = f"{clause} to {b}" if position == 1 else f"To {b}, {clause}"
    else:
        tail = f"by {a} to {b}" if position == 1 else f"to {b} by {a}"
        aux = f"were{neg}" if past else f"have{neg} been"
        clause = f"{obj.capitalize()} {aux} {PART[v]} {tail}"
    if past:
        return f"{clause} before noon. The gate was{bg} open."
    return f"The sensor is{bg} active. {clause} since dawn."


def generate(omit):
    rng = random.Random(SEED)
    # Four disjoint perfect matchings within the two halves of the
    # vocabulary. All Q59 dyads ran across halves.
    groups = [rng.sample(g, 8) for g in (PEOPLE[:8], PEOPLE[8:])]
    pairs = []
    for i in range(4):
        match = []
        for g in groups:
            match.append(tuple(sorted((g[7], g[i]))))
            for k in (1, 2, 3):
                match.append(tuple(sorted((g[(i + k) % 7], g[(i - k) % 7]))))
        rng.shuffle(match)
        pairs.extend(match)
    # Each stratum contains every verb at least once. Overall marginals
    # differ by at most one, with no shared verb, item and count triple.
    fields = [rng.sample(list(f), len(f)) for f in (PAST, ITEMS, NUMBERS)]
    for _ in range(500):
        triples = []
        for j in range(4):
            decks = [
                Counter(d[x % len(d)] for x in range(8 * j, 8 * j + 8)) for d in fields
            ]
            for pair in pairs[8 * j : 8 * j + 8]:
                free = [
                    t
                    for t in itertools.product(*decks)
                    if (*pair, *t) not in omit and t not in triples
                ]
                if not free:
                    break
                t = rng.choice(free)
                triples.append(t)
                for deck, k in zip(decks, t, strict=True):
                    deck[k] -= 1
                    if not deck[k]:
                        del deck[k]
            if len(triples) != 8 * j + 8:
                break
        if len(triples) == 32:
            break
    else:
        raise ValueError("cannot fill fresh panel")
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
                    "id": f"q60-{len(rows):03d}",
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
            r["id"] != f"q60-{j:03d}"
            or r["group"] != "/".join(sorted((a, b)))
            or (r["role"], r["voice"], r["position"]) != (role, v, p)
            or signature(rows[i * 16]["gold"]) != signature(f)
            or (a < b) != (role == 1)
            or (s.index(a) < s.index(b)) != (p == 1)
            or s.count(" not ") != int(f["negative"]) + (i // 8) % 2
            or f["negative"] != bool((j // 8) % 2)
            or sentence(f, v, p, i) != s
        ):
            raise ValueError("transfer drift")
        if f["negative"]:
            parts = s.split(". ")
            target = int(i >= 16)
            parts[target] = parts[target].replace(" not ", " ", 1)
            if ". ".join(parts) != rows[j - 8]["text"]:
                raise ValueError("changed more than transfer polarity")
    if len({signature(r["gold"])[2:] for r in rows}) != 32:
        raise ValueError("duplicate content")
    for i in range(4):
        block = rows[128 * i : 128 * i + 128 : 16]
        if {r["gold"]["verb"] for r in block} != set(PAST) or sorted(
            n for r in block for n in r["group"].split("/")
        ) != sorted(PEOPLE):
            raise ValueError("stratum imbalance")


def build(folder, cache):
    from q55b_generate import parse

    old = inventory(cache)
    previous = set()
    for name in ("turnrun", "nextturn", "q59run", "q59full"):
        root = cache / name
        for row in json.loads((root / "panel.json").read_text()):
            old.add(row["text"], row["gold"])
            if name in ("q59run", "q59full"):
                previous.add(signature(row["gold"])[:2])
        for rec in json.loads((root / "selected.json").read_text()).values():
            for text in rec.values():
                old.add(text, parse(text))
        for key in ("proposals", "picks"):
            for rec in json.loads((root / (key + ".json")).read_text()).values():
                for opt in rec.get("reread", rec)["options"]:
                    old.add(opt["text"], opt["frame"])
        for tag in (
            "source",
            "feedback",
            "mirror",
            "return",
            "cycle",
            "relative",
            "journal",
            "prose",
            "citation",
        ):
            for path in root.glob(tag + "[0-9]*.json"):
                for text in json.loads(path.read_text()):
                    old.add(text, parse(text))
    rows = generate(old.keys)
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
            "emphatic_past": [0, 255],
            "present_perfect": [256, 511],
        },
        "background_denial_rows_inclusive": [[128, 255], [384, 511]],
        "marginal_blocks_by_stratum": [
            {
                key: Counter(r["gold"][key] for r in rows[128 * j : 128 * (j + 1) : 16])
                for key in ("verb", "item", "count")
            }
            for j in range(4)
        ],
        "marginal_blocks": {
            key: Counter(r["gold"][key] for r in rows[::16])
            for key in ("verb", "item", "count")
        },
    }
    for target in (folder, ROOT):
        target.mkdir(parents=True, exist_ok=True)
        (target / "panel.json").write_bytes(data)
        (target / "audit.json").write_text(
            json.dumps(audit, sort_keys=True, indent=2) + "\n"
        )
    batches(folder, "source", sorted((r["text"] for r in rows), key=digest))
    print(audit)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
