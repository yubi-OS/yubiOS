"""Development and locked vector panels. No paired context enters prediction."""

import argparse
import itertools
import random
from pathlib import Path

from q53_data import load, save
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55b_generate import PART
from q65_panel import signature
from q65e_panel import history
from q66b_probe import OLD, edits

TRAIN = 6620342
TEST = 6621342


def sentence(f, passive, date, front):
    a, b, v, n, item, neg = (
        f[k] for k in ("actor", "recipient", "verb", "count", "item", "negative")
    )
    if passive:
        clause = f"{n} {item} were {'not ' if neg else ''}{PART[v]} to {b} by {a}"
    else:
        action = "did not " + v if neg else PAST[v]
        clause = f"{a} {action} {n} {item} to {b}"
    return f"On {date}, {clause}." if front else f"{clause} on {date}."


def training():
    rng = random.Random(TRAIN)
    rows = []
    seen = set()
    for i in range(192):
        a, b = rng.sample(PEOPLE, 2)
        v = rng.choice(sorted(PAST))
        item = rng.choice(ITEMS)
        neg = bool(rng.getrandbits(1))
        ns = rng.sample(NUMBERS, 2)
        ds = [2 + i % 10, 12 + i % 17]
        if i % 4 == 0:
            ds[1] = ns[0] if ns[0] != ds[0] else ns[1]
        if i % 6 == 1:
            ds[1] = 1
        for n, d, passive in itertools.product(ns, ds, (False, True)):
            f = {
                "actor": a,
                "recipient": b,
                "verb": v,
                "count": n,
                "item": item,
                "negative": neg,
            }
            date = f"2024-{(2, 6, 9, 12)[i // 3 % 4]:02d}-{d:02d}"
            s = sentence(f, passive, date, i % 3 == 0)
            if i % 5 == 1:
                s = "The proposal to mail more " + item + " was withdrawn. " + s
            if s in seen:
                raise ValueError("duplicate training text")
            seen.add(s)
            rows.append(
                {"text": s, "fact": f, "day": d, "block": i, "passive": passive}
            )
    return rows


def build(primary):
    rng = random.Random(TEST)
    previous, used = history(primary)
    previous = set(previous)
    used = set(used)
    for row in load(primary / "panel.json"):
        previous.add(row["text"])
        used.update(map(signature, row["facts"]))
    for _, _, text, f, _ in edits():
        previous.add(text)
        used.add(signature(f))
    for row in training():
        previous.add(row["text"])
        used.add(signature(row["fact"]))
    previous.update(load(OLD / "sources.json"))
    used.update(signature(r["fact"]) for r in load(OLD / "gold.json"))
    pairs = list(itertools.combinations(PEOPLE, 2))
    rng.shuffle(pairs)
    reports = []
    for i, (a, b) in enumerate(pairs[:64]):
        for _ in range(500):
            item = rng.choice(ITEMS)
            verb = rng.choice(sorted(PAST))
            nums = rng.sample(NUMBERS, 2)
            facts = [
                {
                    "actor": x,
                    "recipient": y,
                    "verb": verb,
                    "count": n,
                    "item": item,
                    "negative": neg,
                }
                for (x, y), n, neg in itertools.product(
                    ((a, b), (b, a)), nums, (False, True)
                )
            ]
            if not any(signature(f) in used for f in facts):
                break
        else:
            raise ValueError("no new fact")
        used.update(map(signature, facts))
        other = rng.choice([v for v in sorted(PAST) if v != verb])
        competitor = rng.choice(sorted(set(NUMBERS) - set(nums)))
        for f in facts:
            for kind, day in (
                ("equal", f["count"]),
                ("different", competitor),
                ("outside", 13 + (i * 7 + i // 16) % 16),
            ):
                for passive in (False, True):
                    date = f"2025-{(3, 7, 10, 11)[i // 8 % 4]:02d}-{day:02d}"
                    text = sentence(f, passive, date, (i // 4) % 2 == 0)
                    if i % 4 == 1:
                        text = (
                            f"The board did not consider a proposal to {other} more {item}. "
                            + text
                        )
                    if i % 4 == 2:
                        text += f" A request to {other} extra {item} was declined."
                    if text in previous:
                        raise ValueError("duplicate vector text")
                    previous.add(text)
                    reports.append(
                        {
                            "text": text,
                            "block": i,
                            "regime": kind,
                            "passive": passive,
                            "day": day,
                            "fact": f,
                        }
                    )
    if len(reports) != 3072:
        raise ValueError("panel size")
    return reports


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("primary", type=Path)
    args = parser.parse_args()
    for tag, rows in (("train", training()), ("trial", build(args.primary))):
        save(args.folder / (tag + ".json"), [r.pop("text") for r in rows])
        save(args.folder / (tag + "-labels.json"), rows)
        print(tag, len(rows))
