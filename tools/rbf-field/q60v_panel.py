"""Prospective Q60 transfer fixture. No estimator or candidate scorer is called."""

import itertools
import random
from pathlib import Path

from q53_data import load, save, sha
from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55_freeze import digest
from q55b_generate import PART
from q60_crop import screen
from q60_head import PANELS, D

ROOT = D / "q60/validation"
SEED = 600342
KINDS = ("solo", "evening", "plan_yes", "plan_no", "morning_first", "evening_first")


def unused():
    seen = set()
    for name in (*PANELS, "q60", "q60/replica"):
        for row in load(D / name / "panel.json"):
            f = row["gold"]
            seen.add(tuple(sorted((f["actor"], f["recipient"]))))
    pairs = sorted(set(itertools.combinations(sorted(PEOPLE), 2)) - seen)
    if len(seen) != 112 or len(pairs) != 8 or len(set(sum(pairs, ()))) != 16:
        raise ValueError("changed pair inventory")
    return pairs


def clause(clock, f, passive):
    a, b, v = f["actor"], f["recipient"], f["verb"]
    obj = f"{f['count']} {f['item']}"
    if passive:
        verb = "were " + ("not " if f["negative"] else "") + PART[v]
        event = f"{obj} {verb} to {b} by {a}"
    else:
        verb = f"did not {v}" if f["negative"] else PAST[v]
        event = f"{a} {verb} {obj} to {b}"
    return f"the {clock} register records that {event}"


def generate():
    rng = random.Random(SEED)
    rows = []
    for h, pair in enumerate(unused()):
        verbs = rng.sample(tuple(PAST), 6)
        items, amounts = rng.sample(ITEMS, 6), rng.sample(NUMBERS, 6)
        for k, flip, passive, negative in itertools.product(
            range(6), *[(False, True)] * 3
        ):
            a, b = pair[::-1] if flip else pair
            j = (k + 1 + h % 5) % 6
            m = {
                "actor": a,
                "recipient": b,
                "verb": verbs[k],
                "item": items[k],
                "count": amounts[k],
                "negative": negative,
            }
            e = {
                "actor": b,
                "recipient": a,
                "verb": verbs[j],
                "item": items[j],
                "count": amounts[j],
                "negative": negative ^ bool((k + h) % 2),
            }
            am = clause("morning", m, passive)
            pm = clause("evening", e, passive ^ bool((h + k // 2) % 2))
            plan = f"to {verbs[j]} the same {m['item']}"
            views = (
                am,
                pm,
                am + ", despite a proposal " + plan,
                am + ", despite a proposal not " + plan,
                am + ", while " + pm,
                pm + ", while " + am,
            )
            block = len(rows) // len(KINDS)
            for kind, text in zip(KINDS, views, strict=True):
                rows.append(
                    {
                        "id": f"v{block:03d}-{kind}",
                        "group": "/".join(pair),
                        "kind": kind,
                        "text": "T" + text[1:] + ".",
                        "morning": m if kind != "evening" else None,
                        "evening": e
                        if kind == "evening" or kind.endswith("_first")
                        else None,
                        "plan": verbs[j] if kind.startswith("plan_") else None,
                        "passive": passive,
                    }
                )
    return rows


def texts(rows):
    keys = sorted({r["text"] for r in rows}, key=digest)
    if len(keys) != 2304 or len(rows) != len(keys):
        raise ValueError("missing or duplicated inputs")
    return keys


def prepare(folder):
    folder = Path(folder)
    rows = generate()
    keys = texts(rows)
    record = screen(keys)
    if any(record["overlap"].values()):
        raise ValueError("old source or caption")
    save(folder / "panel.json", rows)
    batches(folder, "source", keys)
    receipt = {
        "seed": SEED,
        "sha256": sha(folder / "panel.json"),
        "texts": digest("\n".join(keys)),
        "rows": len(keys),
        "groups": ["/".join(pair) for pair in unused()],
        "views": list(KINDS),
        "history": record,
        "overlap_with_six_reference_dyad_sets": 0,
    }
    save(folder / "audit.json", receipt)
    return receipt
