"""Fresh Q66 vector trials. Generate once before inference with the published Q65e kit."""

import argparse
import itertools
import random
from pathlib import Path

from q53_data import load, save
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55b_generate import PART
from q65_panel import signature
from q65e_panel import history

SEED = 6600342
UNSEEN = ("courier", "donate", "dispatch", "forward")
NAMES = ("Ivo", "Jaya", "Pavel", "Linnea", "Basil", "Amina", "Tariq", "Sonja")


def build(primary):
    old, facts = history(primary)
    dyads = set()
    for row in load(primary / "panel.json"):
        old.add(row["text"])
        for f in row["facts"]:
            facts.add(signature(f))
            if row["type"] in ("single", "request", "agenda"):
                dyads.add(tuple(sorted((f["actor"], f["recipient"]))))
    pairs = [p for p in itertools.combinations(sorted(PEOPLE), 2) if p not in dyads]
    rng = random.Random(SEED)
    rng.shuffle(pairs)
    rows = []

    def emit(text, group, frame, day):
        if text in old:
            raise ValueError("reused text")
        old.add(text)
        rows.append({"text": text, "fact": frame, "group": group, "block": str(i), "day": day})

    for i, (a, b) in enumerate(pairs[:32]):
        for _ in range(500):
            v = rng.choice(list(PAST))
            n, obj = rng.choice(NUMBERS), rng.choice(ITEMS)
            quartet = [
                {"actor": x, "recipient": y, "verb": v, "count": n, "item": obj, "negative": sign}
                for (x, y), sign in itertools.product(((a, b), (b, a)), (False, True))
            ]
            if not any(signature(f) in facts for f in quartet):
                break
        else:
            raise ValueError("quartet exhausted")
        other = rng.choice(sorted(set(PAST) - {v}))
        for f in quartet:
            x, y = f["actor"], f["recipient"]
            act = "did not " + v if f["negative"] else PAST[v]
            part = ("not " if f["negative"] else "") + PART[v]
            clause = (
                f"{x} {act} {n} {obj} to {y}",
                f"To {y}, {x} {act} {n} {obj}",
                f"{n} {obj} were {part} to {y} by {x}",
                f"{y} was {part} {n} {obj} by {x}",
            )[i % 4]
            day = f"2026-11-{i % 28 + 1:02d}"
            emit(f"{clause} on {day}.", "dated", f, day)
            for cue in ("also", "not"):
                background = (
                    f"The board did {cue} consider a suggestion to {other} more {obj}."
                )
                target = f"{clause} on {day}."
                text = " ".join((target, background) if i % 3 else (background, target))
                emit(text, cue, f, day)
        f = quartet[(i // 4) % 4]
        x, y = f["actor"], f["recipient"]
        new = UNSEEN[i % 4]
        act = "did not " + new if f["negative"] else new.rstrip("e") + "ed"
        emit(f"{x} {act} {n} {obj} to {y}.", "new_verb", dict(f, verb=new), None)
        x, y = rng.sample(NAMES, 2)
        act = "did not " + v if f["negative"] else PAST[v]
        emit(
            f"{x} {act} {n} {obj} to {y}.",
            "new_names",
            dict(f, actor=x, recipient=y),
            None,
        )
    if len(rows) != 448:
        raise ValueError("expected 32 blocks")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    trial = build(args.primary)
    save(args.folder / "sources.json", [r.pop("text") for r in trial])
    save(args.folder / "gold.json", trial)
