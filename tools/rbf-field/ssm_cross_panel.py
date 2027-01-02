"""Frozen report populations and inventories. Only the evaluator receives facts."""

import hashlib
import random
import re
from itertools import product

from q53_data import HERE, save
from q55_data import batches
from ssm_cross_challenge import independent, render

ROOT = HERE.parents[1] / "papers/data/rbf-field/constants/transfer"
SEED = 64031
TRAIN = [
    "sent",
    "trundled",
    "carried",
    "airmailed",
    "posted",
    "moved",
    "carted",
    "supplied",
]
TEST = [
    "freighted",
    "airlifted",
    "hauled",
    "couriered",
    "exported",
    "imported",
    "biked",
    "airfreighted",
]
REPLICA = [
    "parachuted",
    "sailed",
    "railed",
    "wheeled",
    "hand-delivered",
    "rushed",
    "drayed",
    "motorcycled",
]
SCENES = {
    "chain": ["0", "01", "12", "23", "3"],
    "cycle": ["01", "12", "23", "03", "!0"],
    "hub": ["012", "0", "1", "2", "+3"],
    "triangle": ["01", "02", "12", "3", "!3"],
    "complete": ["0", "01", "02", "03", "012"],
    "mixed": ["0", "!0", "+0", "!01", "+01"],
    "sparse": ["0", "1", "2", "3", "!0"],
    "bridge": ["01", "0", "02", "23", "3"],
}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def train_sentence(a, v, b, q, sites, k):
    site = " or ".join(sites)
    return (
        f"{a} {v} exactly {q} crates to {b} at {site}.",
        f"{q} crates were {v} to {b} by {a} at {site}.",
        f"At {site}, {a} {v} {q} crates to {b}.",
        f"At {site}, {q} crates were {v} by {a} to {b}.",
        f"The record says {a} {v} {q} crates to {b} at {site}.",
        f"The log records {q} crates {v} to {b} by {a} at {site}.",
    )[k]


def panel():
    rng = random.Random(SEED)
    people = [
        a + b
        for a, b in product(
            ["Josa", "Weri", "Talo", "Revi", "Berna", "Oska"],
            ["vin", "lin", "mora", "pera", "sena", "niro", "yana", "veta"],
        )
    ]
    rng.shuffle(people)
    sites = [
        a + b
        for a, b in product(
            ["Dell", "Fox", "Ash", "Peak", "Grove", "Pine", "Glen", "Cove"],
            [
                "port",
                "hill",
                "view",
                "point",
                "mouth",
                "vale",
                "creek",
                "ford",
                "land",
                "stone",
                "mill",
                "side",
            ],
        )
    ]
    rng.shuffle(sites)
    for i, verb in enumerate(TRAIN + TEST + REPLICA):
        names = people[2 * i : 2 * i + 2]
        stations = sites[4 * i : 4 * i + 4]
        split = ("train", "primary", "replica")[i // 8]
        for j, (scene, domains) in enumerate(SCENES.items()):
            order = rng.sample(range(4), 4)
            slot = rng.sample(range(6), 5)
            size = 2 + (i + 2 * j) % 4
            actor = rng.randrange(2)
            specs = [
                (
                    actor ^ int("!" in s),
                    2 + (size - 1) % 4 if "+" in s else size,
                    [order[int(t)] for t in s if t.isdigit()],
                )
                for s in domains
            ]
            rng.shuffle(specs)
            for style in [0] if split == "train" else [0, 1]:
                for swap in (0, 1):
                    facts = [[y ^ swap, q, loc] for y, q, loc in specs]
                    lines = []
                    for (y, q, loc), k in zip(facts, slot, strict=True):
                        args = (
                            names[y],
                            verb,
                            names[1 - y],
                            q,
                            tuple(stations[t] for t in loc),
                            k,
                        )
                        lines.append(
                            train_sentence(*args)
                            if split == "train"
                            else render(*args, style)
                        )
                    yield {
                        "split": split,
                        "block": i,
                        "scene": scene,
                        "style": style,
                        "swap": swap,
                        "people": names,
                        "stations": stations,
                        "verb": verb,
                        "lines": lines,
                        "facts": facts,
                    }
    for i, journal in enumerate(independent(), 24):
        yield dict(
            journal, split="prose", block=i, scene="independent", style=2, swap=0
        )


def keys(row):
    v = row["verb"]
    a, b = row["people"]
    out = []
    for opening, y, voice, position in product(
        ("Before dawn", "At noon"), range(2), range(2), range(2)
    ):
        u, w = (b, a) if y else (a, b)
        first, second = (w, u) if position else (u, w)
        claim = (
            f"the crates were {v} to {w} by {u}"
            if voice
            else f"{u} {v} the crates to {w}"
        )
        out.append(f"{opening}, {first} and {second} signed the form. Later, {claim}.")
    return out


def read_fields(row, text):
    """Public registry lookup. Do not use templates, record labels or opposite probes."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    counts = {str(i): i for i in range(2, 6)} | dict(
        zip(["two", "three", "four", "five"], range(2, 6), strict=True)
    )
    q = [counts[w] for w in words if w in counts]
    sites = [i for i, n in enumerate(row["stations"]) if n.lower() in words]
    if (
        len(q) != 1
        or not sites
        or any(words.count(n.lower()) != 1 for n in row["people"])
    ):
        raise ValueError("unsupported registry or quantity")
    return q[0], sites


def receipt(row, text, actor):
    q, loc = read_fields(row, text)
    a, b = row["people"][actor], row["people"][1 - actor]
    return f"The register says {q} crates were {row['verb']} to {b} by {a} at {' or '.join(row['stations'][j] for j in loc)}."


def inventory(rows):
    for r in rows:
        yield from keys(r)
        for line in r["lines"]:
            yield line
            for y in (0, 1):
                yield receipt(r, line, y)


def texts(rows):
    return sorted(set(inventory(rows)), key=digest)


def prepare(folder):
    rows = list(panel())
    banks = {
        s: set(inventory([r for r in rows if r["split"] == s]))
        for s in ("train", "primary", "replica", "prose")
    }
    if len(set.union(*banks.values())) != sum(map(len, banks.values())):
        raise ValueError("overlap between splits")
    sentences = texts(rows)
    save(folder / "panels.json", rows)
    batches(folder, "cross", sentences)
    report = {
        "journals": len(rows),
        "mentions": sum(len(r["lines"]) for r in rows),
        "unique": len(sentences),
        "keys": digest("\n".join(sentences)),
        "split_sizes": {k: len(v) for k, v in banks.items()},
        "seed": SEED,
        "model": "@cf/baai/bge-m3",
        "pooling": "cls",
        "width": 1024,
    }
    save(folder / "design.json", report)
    return report
