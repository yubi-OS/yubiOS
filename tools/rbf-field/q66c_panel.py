"""Q66c development pilot. Matched changes, one query at a time."""

import argparse
import itertools
import random
from pathlib import Path

from q53_data import load, save
from q55_frames import FIELDS, ITEMS, NUMBERS, PAST, PEOPLE
from q55b_generate import phrase
from q65_panel import signature
from q65e_panel import history
from q66b_probe import OLD
from q66b_probe import ROOT as B
from q66b_vectors import training

ROOT = B.parent / "q66c"
SEED = 6631342
HELD = (
    "biked",
    "airfreighted",
    "reallocated",
    "reassigned",
    "parachuted",
    "rerouted",
    "hand-delivered",
    "trucked over",
)
NEW = (
    "Soraya",
    "Isandro",
    "Noelle",
    "Xavier",
    "Keziah",
    "Thibault",
    "Leona",
    "Henrik",
    "Yvette",
    "Kwame",
    "Oriana",
    "Ronan",
    "Farida",
    "Vance",
    "Zelda",
    "Elio",
)


def cohort(primary):
    texts, taken = history(primary)
    texts = set(texts)
    taken = set(taken)
    for r in load(primary / "panel.json") + load(B / "panel.json"):
        texts.add(r["text"])
        taken.update(signature({k: f[k] for k in FIELDS}) for f in r["facts"])
    prior = load(B / "trial-labels.json")
    for r in prior + training() + load(OLD / "gold.json"):
        taken.add(signature(r["fact"]))
    for p in (B / "trial.json", B / "train.json", OLD / "sources.json"):
        texts.update(load(p))
    used = {tuple(sorted((r["fact"]["actor"], r["fact"]["recipient"]))) for r in prior}
    pairs = [
        p for p in itertools.combinations(PEOPLE, 2) if tuple(sorted(p)) not in used
    ]
    rng = random.Random(SEED)
    rng.shuffle(pairs)
    out = []

    def add(block, kind, f, t):
        if t in texts:
            raise ValueError("duplicate text")
        texts.add(t)
        out.append({"block": block, "kind": kind, "fact": f, "text": t})

    for i, (a, b) in enumerate(pairs[:32]):
        if rng.getrandbits(1):
            a, b = b, a
        for _ in range(500):
            item = rng.choice(ITEMS)
            v = rng.choice(sorted(PAST))
            n, k, d = rng.sample(NUMBERS, 3)
            facts = [
                {
                    "actor": a,
                    "recipient": b,
                    "item": item,
                    "verb": v,
                    "count": m,
                    "negative": bool(i % 2),
                }
                for m in (n, k)
            ]
            if not any(signature(f) in taken for f in facts):
                break
        else:
            raise ValueError("exhausted")
        for f in facts:
            taken.add(signature(f))
            style = "passive" if i // 2 % 2 else "active"
            x = phrase(f, style)[:-1]

            def stamp(number, block=i):
                return f"2031-{(1, 4, 5, 8)[block // 4 % 4]:02d}-{number:02d}"

            add(i, "plain", f, x + ".")
            add(i, "weekday", f, x + " on Thursday.")
            add(i, "same", f, x + " on " + stamp(f["count"]) + ".")
            add(i, "different", f, x + " on " + stamp(d) + ".")
            add(i, "front", f, "On " + stamp(d) + ", " + x + ".")
            add(i, "words", f, phrase(f, style, True)[:-1] + " on " + stamp(d) + ".")
            add(i, "id", f, f"Record {d} confirms that " + x + ".")
            add(i, "background", f, x + f". The draft listed {d} other {item}.")
        # Exactly matched positive controls for an inventory stress test.
        for kind, names, unlisted in [
            ("known", False, False),
            ("names", True, False),
            ("verbs", False, True),
            ("both", True, True),
        ]:
            left, right = (NEW[i % 16], NEW[(i + 3) % 16]) if names else (a, b)
            past = HELD[(i // 4 + i % 4 * 2) % len(HELD)] if unlisted else PAST[v]
            add(i, kind, None, f"Under seal, {left} {past} {k} {item} to {right}.")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("primary", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    data = cohort(args.primary)
    save(args.work / "queries.json", [r.pop("text") for r in data])
    save(args.work / "labels.json", data)
