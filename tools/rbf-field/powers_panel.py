"""Construct a new 2 x 2 x 2 cube per pair without reading any scores."""

import hashlib
import itertools
import json
import random
import sys
from pathlib import Path

from nexus_panel import history, render, signature
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE

SEED = 271228
EXTRA = [
    "during the county fair",
    "after the lights came on",
    "at the morning meeting",
    "before the evening concert",
    "during the craft market",
    "after the last rehearsal",
    "at the annual gathering",
    "before the first snowfall",
]


def generate(omit):
    rng = random.Random(SEED)
    pairs = list(itertools.product(PEOPLE[:8], PEOPLE[8:]))
    rng.shuffle(pairs)
    rows = []
    for i, pair in enumerate(pairs):
        a, b = sorted(pair)
        choices = list(itertools.product(PAST, ITEMS, NUMBERS))
        rng.shuffle(choices)
        verb, item, n = next(c for c in choices if (a, b, *c) not in omit)
        for role, voice, position in itertools.product((1, -1), repeat=3):
            g = {
                "actor": a if role == 1 else b,
                "recipient": b if role == 1 else a,
                "verb": verb,
                "item": item,
                "count": n,
                "negative": bool(i % 2),
            }
            text = render(
                g,
                0,
                bool((i // 2) % 2),
                EXTRA[(i // 4) % 8],
                "factor",
                "active" if voice == 1 else "passive",
                "actor_first" if position == 1 else "recipient_first",
            )
            rows.append(
                {
                    "id": f"cube-{len(rows):03d}",
                    "group": a + "/" + b,
                    "role": role,
                    "voice": voice,
                    "position": position,
                    "text": text,
                    "gold": g,
                }
            )
    return rows


def check(rows):
    if len(rows) != 512 or len({r["text"] for r in rows}) != 512:
        raise ValueError("missing or repeated input")
    for j in range(0, 512, 8):
        block = rows[j : j + 8]
        if len({signature(r["gold"]) for r in block}) != 1 or [
            (r["role"], r["voice"], r["position"]) for r in block
        ] != list(itertools.product((1, -1), repeat=3)):
            raise ValueError("incomplete cube")
        for r in block:
            a, b = r["gold"]["actor"], r["gold"]["recipient"]
            if (a < b) != (r["role"] == 1) or (
                r["text"].index(a) < r["text"].index(b)
            ) != (r["position"] == 1):
                raise ValueError("role or mention order")
            if (" were " in r["text"]) != (r["voice"] == -1) or (
                " not " in r["text"]
            ) != r["gold"]["negative"]:
                raise ValueError("grammar")


def build(folder, cache):
    old, _ = history(cache)
    for r in json.loads((folder.parent / "nexus/panel.json").read_text()):
        old.add(r["text"], r["gold"])
    for name in ("proposals", "picks"):
        records = json.loads((cache / "nx" / (name + ".json")).read_text())
        for g in records.values():
            for item in g.get("reread", g)["options"]:
                old.add(item["text"], item["frame"])
    for tag in ("source", "mirror", "feedback", "return"):
        for f in (cache / "nx").glob(tag + "[0-9]*.json"):
            old.text.update(json.loads(f.read_text()))
    rows = generate(old.keys)
    check(rows)
    overlap = old.overlap(rows)
    if any(overlap.values()):
        raise ValueError(overlap)
    panel = (json.dumps(rows, separators=(",", ":")) + "\n").encode()
    folder.mkdir(exist_ok=True)
    (folder / "panel.json").write_bytes(panel)
    meta = {
        "seed": SEED,
        "keys": len(old.keys),
        "texts": len(old.text),
        "overlap": overlap,
        "rows": len(rows),
        "blocks": len({r["group"] for r in rows}),
        "sha256": hashlib.sha256(panel).hexdigest(),
    }
    (folder / "audit.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(meta)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
