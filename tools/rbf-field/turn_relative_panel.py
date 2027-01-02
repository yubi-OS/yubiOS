"""Secondary frozen transfer panel. No scores enter case selection.

Generate with python tools/rbf-field/turn_relative_panel.py nextturn .
The first 16 cubes use recipient clefts, the last 16 person-relatives.
In each half, eight cubes have the old control wording and eight the new.
The voice bit describes the transfer verb, not a matrix copula.
"""

import hashlib
import itertools
import json
import random
import sys
from collections import Counter
from pathlib import Path

from nexus_panel import SPELL, signature
from powers_panel import EXTRA
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from turn_panel import CELLS, inventory, wording

SEED = 271231


def context(i):
    # Two blocks per time per half. Alternate polarity and digit/spelling.
    held = i // 8 % 2
    return 4 * (i % 8) + 2 * ((i // 2 % 2) ^ held) + ((i % 2) ^ held)


def sentence(f, voice, position, i):
    k = context(i)
    if voice == -1 or position == 1:
        return wording(f, voice, position, k, bool(i // 8 % 2))
    a, b = f["actor"], f["recipient"]
    verb = "did not " + f["verb"] if f["negative"] else PAST[f["verb"]]
    n = SPELL[f["count"] - 2] if k % 4 >= 2 else f["count"]
    when = EXTRA[k // 4]
    clause = f"to whom {a} {verb} {n} {f['item']}"
    if i < 16:
        return f"{when.capitalize()}, it was {b} {clause}."
    return f"{b} is the person {clause} {when}."


def generate(omit):
    rng = random.Random(SEED)
    left, right = list(PEOPLE[:8]), list(PEOPLE[8:])
    rng.shuffle(left)
    rng.shuffle(right)
    # One perfect matching per wording/control cell. Distribute each
    # vocabulary as evenly as possible both within halves and overall.
    fields = [rng.sample(list(d), len(d)) for d in (PAST, ITEMS, NUMBERS)]
    rows = []
    for wave in (0, 1):
        pairs = []
        for offset in (2 * wave, 2 * wave + 1):
            matching = [
                tuple(sorted((a, right[(j + offset) % 8]))) for j, a in enumerate(left)
            ]
            rng.shuffle(matching)
            pairs.extend(matching)
        for _ in range(256):
            decks = [
                Counter(d[(16 * wave + j) % len(d)] for j in range(16)) for d in fields
            ]
            chosen = []
            for pair in pairs:
                free = [
                    triple
                    for triple in itertools.product(*decks)
                    if (*pair, *triple) not in omit
                ]
                if not free:
                    break
                chosen.append(rng.choice(free))
                for deck, value in zip(decks, chosen[-1], strict=True):
                    deck[value] -= 1
                    if not deck[value]:
                        del deck[value]
            if len(chosen) == 16:
                break
        else:
            raise ValueError("exhausted fresh events")
        for (a, b), (verb, item, n) in zip(pairs, chosen, strict=True):
            i = len(rows) // 8
            for role, voice, position in CELLS:
                f = {
                    "actor": a if role == 1 else b,
                    "recipient": b if role == 1 else a,
                    "verb": verb,
                    "item": item,
                    "count": n,
                    "negative": bool(context(i) % 2),
                }
                rows.append(
                    {
                        "id": f"relative-{len(rows):03d}",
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
        or len({signature(r["gold"]) for r in rows}) != 32
        or len({r["text"] for r in rows}) != 256
    ):
        raise ValueError("missing or repeated case")
    for j, r in enumerate(rows):
        i = j // 8
        f = r["gold"]
        text = r["text"]
        a, b = f["actor"], f["recipient"]
        y, v, p = CELLS[j % 8]
        if (
            r["id"] != f"relative-{j:03d}"
            or r["group"] != "/".join(sorted((a, b)))
            or (r["role"], r["voice"], r["position"]) != (y, v, p)
            or signature(rows[i * 8]["gold"]) != signature(f)
            or (a < b) != (y == 1)
            or (text.index(a) < text.index(b)) != (p == 1)
            or (" were " in text) != (v == -1)
            or (" not " in text) != f["negative"]
            or f["negative"] != bool(context(i) % 2)
            or "was the one to whom" in text
            or sentence(f, v, p, i) != text
        ):
            raise ValueError("invalid transfer")


def build(folder, cache):
    from q55b_generate import parse

    old = inventory(cache)
    prev = cache / "turnrun"
    for r in json.loads((prev / "panel.json").read_text()):
        old.add(r["text"], r["gold"])
    for name in ("proposals", "picks"):
        for rec in json.loads((prev / (name + ".json")).read_text()).values():
            for o in rec.get("reread", rec)["options"]:
                old.add(o["text"], o["frame"])
    for tag in ("source", "feedback", "mirror", "return", "cycle"):
        for path in prev.glob(tag + "[0-9]*.json"):
            for t in json.loads(path.read_text()):
                old.add(t, parse(t))
    rows = generate(old.keys)
    overlap = old.overlap(rows)
    if any(overlap.values()) or any(parse(r["text"]) is not None for r in rows):
        raise ValueError("prior text, event signature or literal caption overlap")
    data = (json.dumps(rows, separators=(",", ":")) + "\n").encode()
    audit = {
        "rows": 256,
        "blocks": 32,
        "seed": SEED,
        "sha256": hashlib.sha256(data).hexdigest(),
        "keys": len(old.keys),
        "texts": len(old.text),
        "overlap": overlap,
        "literal_captions": 0,
        "literal_one_to_whom_probes": 0,
        "split_rows": {"cleft": [0, 127], "person_relative": [128, 255]},
        "negative_blocks_per_split": 8,
        "recipient_active_per_split": 32,
        "old_control_groups_per_split": 8,
        "new_control_groups_per_split": 8,
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "panel.json").write_bytes(data)
    (folder / "audit.json").write_text(
        json.dumps(audit, indent=2, sort_keys=True) + "\n"
    )
    print(audit)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
