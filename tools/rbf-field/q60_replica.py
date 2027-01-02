"""Held-out transfer to a named relative after the primary reader is locked.

The record is the source of the assertion. A role is attributed in that record,
not established in the world. One exact transfer interval is assumed per pair.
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
from q55b_generate import parse
from q60_panel import ROOT
from q60_panel import SEED as PRIMARY_SEED
from turn_panel import CELLS, inventory

SEED = 606011


def sentence(f, voice, pos, i):
    a, b, v = f["actor"], f["recipient"], f["verb"]
    obj = f"{SPELL[f['count'] - 2] if i % 2 else f['count']} {f['item']}"
    neg = " not" if f["negative"] else ""
    bg = " not" if i >= 8 else ""
    if voice == 1:
        clause = f"did{neg} {v} {obj}"
        tail = f"who {clause} to {b}" if pos == 1 else f"to whom {a} {clause}"
    else:
        clause = f"{obj} were{neg} {PART[v]}"
        tail = f"by whom {clause} to {b}" if pos == 1 else f"to whom {clause} by {a}"
    return f"The record names {a if pos == 1 else b} as the person {tail} after lunch. The alarm was{bg} loud."


def generate(omit):
    # Two further disjoint rounds of the same whole-name perfect matchings.
    base = random.Random(PRIMARY_SEED)
    groups = [base.sample(group, 8) for group in (PEOPLE[:8], PEOPLE[8:])]
    rng = random.Random(SEED)
    fields = [rng.sample(list(d), len(d)) for d in (PAST, ITEMS, NUMBERS)]
    rows = []
    triples = set()
    for i in (4, 5):
        pairs = []
        for g in groups:
            pairs.append(tuple(sorted((g[7], g[i]))))
            pairs += [
                tuple(sorted((g[(i + k) % 7], g[(i - k) % 7]))) for k in (1, 2, 3)
            ]
        rng.shuffle(pairs)
        for _ in range(256):
            remaining = [
                Counter(d[j % len(d)] for j in range((i - 4) * 8, (i - 3) * 8))
                for d in fields
            ]
            selected = []
            for pair in pairs:
                options = [
                    v
                    for v in itertools.product(*remaining)
                    if v not in triples
                    and v not in selected
                    and (*pair, *v) not in omit
                ]
                if not options:
                    break
                choice = rng.choice(options)
                selected.append(choice)
                for k, bag in zip(choice, remaining, strict=True):
                    bag[k] -= 1
                    if not bag[k]:
                        del bag[k]
            if len(selected) == 8:
                break
        else:
            raise ValueError("no fresh assignment")
        triples.update(selected)
        for (a, b), (verb, item, n) in zip(pairs, selected, strict=True):
            for neg, (role, v, p) in itertools.product((False, True), CELLS):
                f = {
                    "actor": a if role == 1 else b,
                    "recipient": b if role == 1 else a,
                    "item": item,
                    "verb": verb,
                    "count": n,
                    "negative": neg,
                }
                rows.append(
                    {
                        "id": f"q60r-{len(rows):03d}",
                        "group": f"{a}/{b}",
                        "role": role,
                        "voice": v,
                        "position": p,
                        "text": sentence(f, v, p, len(rows) // 16),
                        "gold": f,
                    }
                )
    check(rows)
    return rows


def check(rows):
    if (
        len(rows) != 256
        or len({r["group"] for r in rows}) != 16
        or len({r["text"] for r in rows}) != 256
        or len({signature(r["gold"])[2:] for r in rows}) != 16
    ):
        raise ValueError("incomplete transfer")
    for i, r in enumerate(rows):
        role, v, p = CELLS[i % 8]
        f = r["gold"]
        a, b = f["actor"], f["recipient"]
        text = r["text"]
        if (
            r["id"] != f"q60r-{i:03d}"
            or r["group"] != "/".join(sorted((a, b)))
            or (r["role"], r["voice"], r["position"]) != (role, v, p)
            or (a < b) != (role == 1)
            or (text.index(a) < text.index(b)) != (p == 1)
            or f["negative"] != bool(i % 16 >= 8)
            or signature(f) != signature(rows[(i // 16) * 16]["gold"])
            or text != sentence(f, v, p, i // 16)
            or (f["negative"] and text.replace(" not ", " ", 1) != rows[i ^ 8]["text"])
        ):
            raise ValueError("invalid transfer")
    for ix in (0, 128):
        block = rows[ix : ix + 128 : 16]
        if sorted(n for r in block for n in r["group"].split("/")) != sorted(
            PEOPLE
        ) or {r["gold"]["verb"] for r in block} != set(PAST):
            raise ValueError("imbalance")


def build(folder, cache):
    old = inventory(cache)
    previous = set()
    for name in ("turnrun", "nextturn", "q59run", "q59full", "q60run"):
        base = cache / name
        for r in json.loads((base / "panel.json").read_text()):
            old.add(r["text"], r["gold"])
            if name.startswith(("q59", "q60")):
                previous.add(r["group"])
        # Freeze the primary menu only. No primary choices have been scored.
        if name == "q60run":
            for texts in json.loads((base / "menu.json").read_text()).values():
                for text in texts:
                    old.add(text, parse(text))
            continue
        for rec in json.loads((base / "selected.json").read_text()).values():
            for text in rec.values():
                old.add(text, parse(text))
        for key in ("proposals", "picks"):
            path = base / (key + ".json")
            if path.exists():
                for rec in json.loads(path.read_text()).values():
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
            for part in base.glob(tag + "[0-9]*.json"):
                for text in json.loads(part.read_text()):
                    old.add(text, parse(text))
    rows = generate(old.keys)
    overlap = old.overlap(rows)
    pairs = len(previous.intersection(r["group"] for r in rows))
    if any(overlap.values()) or pairs or any(parse(r["text"]) for r in rows):
        raise ValueError("historical overlap")
    data = (json.dumps(rows, separators=(",", ":")) + "\n").encode()
    audit = {
        "rows": 256,
        "blocks": 16,
        "matched_pairs": 128,
        "negative_rows": 128,
        "seed": SEED,
        "name_seed": PRIMARY_SEED,
        "keys": len(old.keys),
        "texts": len(old.text),
        "overlap": overlap,
        "q59_and_primary_pair_overlap": pairs,
        "sha256": hashlib.sha256(data).hexdigest(),
        "background_denial_rows_inclusive": [128, 255],
        "family": "named_relative",
        "marginal_blocks": {
            k: Counter(r["gold"][k] for r in rows[::16])
            for k in ("verb", "count", "item")
        },
    }
    for target in (folder, ROOT / "replica"):
        target.mkdir(exist_ok=True, parents=True)
        (target / "panel.json").write_bytes(data)
        (target / "audit.json").write_text(
            json.dumps(audit, sort_keys=True, indent=2) + "\n"
        )
    batches(folder, "source", sorted((r["text"] for r in rows), key=digest))
    print(audit)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
