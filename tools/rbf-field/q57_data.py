"""Frozen authored worlds for Q57. No world labels in the public scorer input."""

import itertools
import random
import sys
from pathlib import Path

import q57_replica
from q53_data import D as Q53
from q53_data import load, save, sha
from q55_frames import FIELDS, ITEMS, NUMBERS, PAST, PEOPLE, challenge
from q55_freeze import digest
from q55b_generate import PART, WORDS

D = Q53.parent / "q57"
FAMILIES = (
    "shared",
    "repeat",
    "reciprocal",
    "dispute",
    "denial",
    "singleton",
    "chain",
    "hidden",
)
SETS = {"pilot": 6, "reference": 80, "calibration": 20, "test": 40, "replica": 40}
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")
SHIFTS = ("early", "late")
LOC = ("north", "east", "west", "south")


def signature(f):
    return (*sorted([f["actor"], f["recipient"]]), f["verb"], f["item"], f["count"])


def render(f, voice, order, variant):
    a, b, v, n, t, neg = (f[k] for k in FIELDS)
    obj = f"{n if variant % 2 else WORDS[n - 2]} {t}"
    first = order == "actor_first"
    if voice == "active":
        verb = ("did not " + v) if neg else PAST[v]
        s = (
            f"{a} {verb} exactly {obj} to {b}"
            if first
            else f"to {b}, {a} {verb} exactly {obj}"
        )
    else:
        roles = f"by {a} to {b}" if first else f"to {b} by {a}"
        s = f"exactly {obj} were {PART[v]} {roles}"
        if neg:
            s = "it is false that " + s
    return (
        (
            "The record says ",
            "The witness says ",
            "According to the clerk, ",
            "The entry reads ",
        )[variant]
        + s
        + "."
    )


def stamp(slot):
    day, shift, place = slot
    return f"The {shift} shift on {day} at the {place} office."


def note(name, kind):
    return f"{name} signed the {kind} copy."


def generate():
    rng = random.Random(570033)
    past = [*challenge()]
    for name in ("q55b_blind", "q55_phrases", "q56_blind", "q56v_blind"):
        past.extend(load(Path(__file__).with_name(name + ".json")))
    for name in ("q56", "q56v"):
        for r in load(D.parent / name / "rows.json"):
            if r.get("gold") and "actor" in r["gold"]:
                past.append(r["gold"])
    used = {signature(f) for f in past}
    worlds = {}
    for split, count in SETS.items():
        pools = []
        for p in range(count):
            pool = []
            pairs = rng.sample(
                list(itertools.product(PEOPLE[:8], PEOPLE[8:])),
                4 if split != "replica" else 2,
            )
            families = rng.sample(FAMILIES, len(FAMILIES))
            for idx, fam in enumerate(families):
                a, b = pairs[idx % len(pairs)]
                if rng.randrange(2):
                    a, b = b, a
                while True:
                    f = {
                        "actor": a,
                        "recipient": b,
                        "verb": rng.choice(list(PAST)),
                        "count": rng.choice(NUMBERS),
                        "item": rng.choice(ITEMS),
                        "negative": False,
                    }
                    if signature(f) not in used:
                        break
                used.add(signature(f))
                f["negative"] = fam not in ("reciprocal", "dispute", "denial") and bool(
                    rng.randrange(2)
                )
                slots = rng.sample(list(itertools.product(DAYS, SHIFTS, LOC)), 2)
                styles = rng.sample(
                    list(
                        itertools.product(
                            ("active", "passive"),
                            ("actor_first", "recipient_first"),
                            range(4),
                        )
                    ),
                    3,
                )
                if fam in ("repeat", "shared", "hidden") and rng.random() < 0.5:
                    styles[1] = styles[0]
                if fam == "chain":
                    styles[2] = styles[0]
                hidden_flip = bool(rng.randrange(2))
                for j in range(1 if fam == "singleton" else 3 if fam == "chain" else 2):
                    reverse = j and (
                        fam in ("reciprocal", "dispute")
                        or fam == "hidden"
                        and hidden_flip
                    )
                    g = {
                        **f,
                        "actor": b if reverse else a,
                        "recipient": a if reverse else b,
                    }
                    if fam == "denial":
                        g["negative"] = bool(j)
                    other = int(bool(j) and fam in ("repeat", "reciprocal"))
                    vo, order, v = styles[j]
                    renderer = q57_replica.render if split == "replica" else render
                    text = renderer(g, vo, order, v)
                    # Independent noisy records. No event or relation labels.
                    who = rng.choice(("actor", "recipient"))
                    kind = "outgoing" if who == "actor" else "incoming"
                    if rng.random() < 0.2:
                        kind = "incoming" if kind == "outgoing" else "outgoing"
                    cue = note(g[who], kind)
                    time = stamp(slots[other])
                    if fam == "hidden":
                        time = cue = ""
                    if fam == "chain" and j == 2:
                        cue = pool[-2]["cue"]
                    pool.append(
                        {
                            "text": text,
                            "time": time,
                            "cue": cue,
                            "voice": vo,
                            "order": order,
                            "gold": g,
                            "family": fam,
                            "scenario": f"{split}-{p}-{idx}",
                            "event": f"{split}-{p}-{idx}-{other}",
                            "unknown": fam == "hidden",
                        }
                    )
            rng.shuffle(pool)
            pools.append(pool)
        worlds[split] = pools
    return worlds


def inventory(root):
    data = generate()
    save(root / "worlds.json", data)
    save(
        root / "pilot.json",
        [[[r[k] for k in ("text", "time", "cue")] for r in p] for p in data["pilot"]],
    )
    items = [r for k in data if k != "pilot" for p in data[k] for r in p]
    sources = sorted({r["text"] for r in items} | set(q57_replica.stress()), key=digest)
    notes = {r[k] for r in items for k in ("cue", "time") if r[k]}
    from q55_data import batches

    batches(root, "source", sources)
    batches(root, "window", sorted(notes, key=digest))
    save(
        root / "design.json",
        {
            "scenarios": {k: len(v) * 8 for k, v in data.items()},
            "rows": len(items),
            "unique": len(sources),
            "stress": len(q57_replica.stress()),
            "notes": len(notes),
            "worlds": sha(root / "worlds.json"),
            "pilot": sha(root / "pilot.json"),
        },
    )


if __name__ == "__main__":
    inventory(Path(sys.argv[1]))
