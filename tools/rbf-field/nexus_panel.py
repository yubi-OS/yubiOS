"""Frozen Nexus validation panels. Generation uses Python stdlib and q55_frames.

The optional --audit flag rebuilds Q58v's older inventory (requires the PR
research environment). --cache-root also inspects the older local JSON caches.
No embeddings, role scores or outcomes enter selection.
"""

import argparse
import hashlib
import itertools
import json
import random
import re
from collections import Counter
from pathlib import Path

from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE

SEED = 842061
PART = {**PAST, "give": "given", "show": "shown"}
SPELL = [
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
]
TIMES = (
    "during the lantern festival",
    "after the ferry docked",
    "before the library reopened",
    "as the final bell rang",
    "during the orchard tour",
    "after the last train left",
    "before the curtain rose",
    "on the evening of the parade",
)
# Frozen first available offsets into each independently shuffled count deck.
# Replaying the fixed panel does not require the earlier private caches.
SKIPS = {
    6: 1,
    20: 1,
    23: 1,
    45: 1,
    46: 1,
    59: 1,
    79: 1,
    83: 1,
    84: 2,
    85: 1,
    88: 2,
    93: 1,
    94: 1,
    98: 1,
    102: 1,
    103: 1,
    111: 2,
    117: 2,
}


def signature(f):
    return (*sorted((f["actor"], f["recipient"])), f["verb"], f["item"], f["count"])


def history(cache_root=None):
    from q58v_data import blocks, previous

    old = previous()
    for pools in blocks()[0].values():
        for pool in pools:
            for r in pool:
                old.add(r["text"], r["gold"])
    public = {"keys": len(old.keys), "strings": len(old.text)}
    if cache_root:
        # Screen raw arrays, model outputs and proposals as well as the labeled panels.
        def visit(node):
            if isinstance(node, dict):
                if (
                    all(
                        k in node
                        for k in ("actor", "recipient", "verb", "item", "count")
                    )
                    and node["actor"] in PEOPLE
                    and node["recipient"] in PEOPLE
                ):
                    old.keys.add(signature(node))
                for value in node.values():
                    visit(value)
            elif isinstance(node, list):
                for value in node:
                    visit(value)
            elif isinstance(node, str) and " " in node:
                old.text.add(node)

        for folder in ("work55", "work56", "work56v", "work57", "work58", "work58v"):
            files = list((cache_root / folder).glob("*.json"))
            if not files:
                raise FileNotFoundError(folder)
            for p in files:
                visit(json.loads(p.read_text()))
    forms = {w: v for v in PAST for w in (v, PAST[v], PART[v])}
    numbers = {k: n for n, w in zip(NUMBERS, SPELL) for k in (w, str(n))}
    # Conservative Cartesian screen for texts without structured event labels.
    for line in old.text:
        tokens = set(re.findall(r"\w+", line))
        names = sorted(tokens.intersection(PEOPLE))
        if len(names) >= 2:
            lower = {s.lower() for s in tokens}
            for (a, b), v, t, c in itertools.product(
                itertools.combinations(names, 2),
                lower.intersection(forms),
                lower.intersection(ITEMS),
                lower.intersection(numbers),
            ):
                old.keys.add((a, b, forms[v], t, numbers[c]))
    return old, public


def render(g, code, spelled, when, panel, voice, order):
    a, b, v = g["actor"], g["recipient"], g["verb"]
    n = SPELL[g["count"] - 2] if spelled else g["count"]
    obj = f"{n} {g['item']}"
    active = "did not " + v if g["negative"] else PAST[v]
    passive = ("not " if g["negative"] else "") + PART[v]
    front = order == "recipient_first"
    if panel == "factor":
        if voice == "active":
            clause = (
                f"To {b}, {a} {active} {obj}" if front else f"{a} {active} {obj} to {b}"
            )
        else:
            tail = f"to {b} by {a}" if front else f"by {a} to {b}"
            clause = f"{obj.capitalize()} were {passive} {tail}"
        return f"{clause} {when}."
    if front:
        return (
            f"At the depot, {b} was {passive} {obj} by {a}.",
            f"The log records that {obj} were {passive} to {b} by {a}.",
            f"To {b}, {a} {active} {obj} during the break.",
            f"According to the clerk, {b} was {passive} {obj} by {a} just before lunch.",
        )[code]
    return (
        f"At the information booth, {a} {active} {b} {obj}.",
        f"The note confirms that {a} {active} {obj} to {b}.",
        f"As the queue began to move, {a} {active} {b} {obj}.",
        f"The register shows that {obj} were {passive} by {a} to {b}.",
    )[code]


def generate(exclude=None):
    rng = random.Random(SEED)
    result, offsets, seen = [], [], set(exclude or ())
    for panel in ("primary", "factor"):
        # Shuffle independently. The same 64 name pairs occur in each wave.
        pairs = [sorted((a, b)) for a in PEOPLE[:8] for b in PEOPLE[8:]]
        rng.shuffle(pairs)
        verbs = [v for _ in range(11) for v in PAST][:64]
        items = list(ITEMS) * 6 + list(ITEMS[:4])
        rng.shuffle(verbs)
        rng.shuffle(items)
        for i, (a, b) in enumerate(pairs):
            recipient_first = bool(i % 2)
            if i & 2:
                a, b = b, a
            g = {
                "actor": a,
                "recipient": b,
                "verb": verbs[i],
                "item": items[i],
                "negative": bool(i & 4),
            }
            deck = list(NUMBERS)
            rng.shuffle(deck)
            if exclude is not None:
                offset = next(
                    j
                    for j, n in enumerate(deck)
                    if signature(dict(g, count=n)) not in seen
                )
            else:
                offset = SKIPS.get(len(offsets), 0)
            offsets.append(offset)
            g["count"] = deck[offset]
            assert signature(g) not in seen
            seen.add(signature(g))
            if panel == "primary":
                order = "recipient_first" if recipient_first else "actor_first"
                conditions = [(g, None, order)]
                if i < 32:
                    conditions.append((dict(g, actor=b, recipient=a), None, order))
            else:
                conditions = [
                    (g, v, o)
                    for v in ("active", "passive")
                    for o in ("actor_first", "recipient_first")
                ]
            for j, (frame, voice, order) in enumerate(conditions):
                text = render(
                    frame,
                    (i // 8) % 4,
                    bool((i // 8 + i) % 2),
                    TIMES[(i // 8 + i) % 8],
                    panel,
                    voice,
                    order,
                )
                result.append(
                    {
                        "id": f"{panel}-{i:02d}-{j}",
                        "panel": panel,
                        "group": "/".join(sorted((a, b))),
                        "order": order,
                        "voice": voice,
                        "text": text,
                        "gold": frame,
                    }
                )
    check(result)
    return result, {i: n for i, n in enumerate(offsets) if n}


def check(rows):
    assert (
        len(rows)
        == len({r["text"] for r in rows})
        == len({r["id"] for r in rows})
        == 352
    )
    assert len({signature(r["gold"]) for r in rows}) == 128
    for r in rows:
        f = r["gold"]
        tokens = re.findall(r"\w+", r["text"])
        assert sorted(t for t in tokens if t in PEOPLE) == r["group"].split("/")
        assert ("not" in tokens) == f["negative"]
        assert f["item"] in tokens
        assert (
            str(f["count"]) in tokens
            or SPELL[f["count"] - 2] in r["text"].lower().split()
        )
        assert (r["text"].index(f["actor"]) < r["text"].index(f["recipient"])) == (
            r["order"] == "actor_first"
        )
    for panel, n in [("primary", 96), ("factor", 256)]:
        wave = [r for r in rows if r["panel"] == panel]
        assert len(wave) == n and len({r["group"] for r in wave}) == 64
        for group in {r["group"] for r in wave}:
            block = [r for r in wave if r["group"] == group]
            f = block[0]["gold"]
            if panel == "primary":
                assert len(block) in (1, 2)
                if len(block) == 2:
                    assert block[1]["gold"] == dict(
                        f, actor=f["recipient"], recipient=f["actor"]
                    )
            else:
                assert len(block) == 4 and all(r["gold"] == f for r in block)
                assert len({(r["voice"], r["order"]) for r in block}) == 4
        cells = Counter(
            (
                r["gold"]["actor"] < r["gold"]["recipient"],
                r["order"],
                r["voice"],
                r["gold"]["negative"],
            )
            for r in wave
        )
        assert set(cells.values()) == {12 if panel == "primary" else 16}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("target", type=Path)
    p.add_argument("--audit", action="store_true")
    p.add_argument("--cache-root", type=Path)
    args = p.parse_args()
    rows, _ = generate()
    data = (json.dumps(rows, separators=(",", ":")) + "\n").encode()
    args.target.parent.mkdir(exist_ok=True, parents=True)
    args.target.write_bytes(data)
    if args.audit or args.cache_root:
        old, public = history(args.cache_root)
        overlap = old.overlap(rows)
        assert not any(overlap.values())
        if args.cache_root:
            assert generate(old.keys)[1] == SKIPS
        report = {
            "rows": len(rows),
            "sha256": hashlib.sha256(data).hexdigest(),
            "signatures": 128,
            "earlier_labeled_inventory": public,
            "extended_keys": len(old.keys),
            "extended_strings": len(old.text),
            "local_caches": bool(args.cache_root),
            "overlap": overlap,
        }
        args.target.with_name("panel-audit.json").write_text(
            json.dumps(report, indent=2) + "\n"
        )


if __name__ == "__main__":
    main()
