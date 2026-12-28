"""G5. Enroll references before building observations, using fixed public registries."""

from itertools import product
from pathlib import Path

import ssm_arch_q56
import ssm_arch_replica as replica
from q53_data import save
from q55_data import batches
from ssm_cross_panel import ROOT, digest, keys, panel, read_fields, receipt, texts

OUT = ROOT.parent / "archimedes"
ORDER = ("active_actor", "active_recipient", "passive_actor", "passive_recipient")
VERBS = [
    "dispatched",
    "forwarded",
    "relayed",
    "entrusted",
    "delivered",
    "ferried",
    "shuttled",
    "conveyed",
    "transferred",
    "trucked",
    "transported",
    "shipped",
]


def registries():
    stems = [
        "Yerm",
        "Taln",
        "Uvra",
        "Zerin",
        "Quin",
        "Vero",
        "Luni",
        "Araza",
        "Ezon",
        "Walmi",
        "Kovi",
        "Harzu",
    ]
    for i, v in enumerate(VERBS):
        yield {
            "block": 50 + i,
            "verb": v,
            "people": [stems[i] + "elle", stems[(i + 5) % 12] + "orin"],
            "stations": [
                stems[(i + 8) % 12] + suffix
                for suffix in ("wick", "ford", "moor", "stead")
            ],
        }


def templates(a, b, v, q, place):
    return [
        f"At {place} the dispatch sheet shows that {a} {v} {q} crates to {b}.",
        f"At {place} the dispatch sheet names {b} as the recipient of {q} crates that {a} {v}.",
        f"At {place} the dispatch sheet shows that {q} crates were {v} by {a} to {b}.",
        f"At {place} the dispatch sheet shows that {q} crates were {v} to {b} by {a}.",
        f"During loading at {place}, {a} {v} {q} crates to {b}.",
        f"During loading at {place}, the recipient was {b} and the person who {v} the {q} crates was {a}.",
        f"During loading at {place}, {q} crates were {v} by {a} to {b}.",
        f"During loading at {place}, {q} crates were {v} to {b} by {a}.",
    ]


def anchors(reg):
    """Every enrolled example has the same quantity and site. Return seven pairs."""
    place = reg["stations"][0]
    v = reg["verb"]

    def forms(a, b):
        return [
            f"The register says 2 crates were {v} to {b} by {a} at {place}.",
            f"The register says {a} {v} 2 crates to {b} at {place}.",
            f"The register says that to {b}, {a} {v} 2 crates at {place}.",
            f"The register says 2 crates were {v} by {a} to {b} at {place}.",
            f"At {place}, 2 crates were {v} to {b} by {a}.",
            f"Under the loading order, 2 crates were {v} to {b} by {a} at {place}.",
            f"According to the clerk, 2 crates were {v} to {b} by {a} at {place}.",
        ]

    a, b = reg["people"]
    return [list(pair) for pair in zip(forms(a, b), forms(b, a), strict=True)]


def generate():
    registered = [
        (split, r, anchors(r))
        for split, rs in (("primary", registries()), ("replica", replica.registries()))
        for r in rs
    ]
    if len({r["verb"] for _, r, _ in registered}) != 24:
        raise ValueError("overlap")
    for split, r, refs in registered:
        render = templates if split == "primary" else replica.templates
        people = r["people"]
        pairs = []
        contexts = []
        for count, site in product(range(2, 6), range(4)):
            if (count, site) == (2, 0):
                continue
            site_name = r["stations"][site]
            fake = f"{people[0]} {people[1]} {count} {site_name}"
            pair = [receipt(r, fake, y) for y in range(2)]
            pairs.append(pair)
            if site == (count - 1) % 4:
                x = [
                    render(people[y], people[1 - y], r["verb"], count, site_name)
                    for y in range(2)
                ]
                pair_forms = [list(t) for t in zip(*x, strict=True)]
                for strings in pair_forms:
                    for y, line in enumerate(strings):
                        if (
                            read_fields(r, line) != (count, [site])
                            or receipt(r, line, y) != pair[y]
                        ):
                            raise ValueError("field drift")
                        if (line.index(people[y]) < line.index(people[1 - y])) != (
                            pair_forms.index(strings) % 2 == 0
                        ):
                            raise ValueError("mention drift")
                contexts.append(pair_forms)
        if len(contexts) != 4 or any(len(u) != 8 for u in contexts):
            raise ValueError("unbalanced contexts")
        yield {
            "split": split,
            "registry": r,
            "keys": keys(r),
            "anchors": refs,
            "receipts": pairs,
            "originals": contexts,
        }


def inventory(records):
    strings = []
    for r in records:
        strings.extend(r["keys"])
        for pairs in [r["anchors"], r["receipts"], *r["originals"]]:
            for pair in pairs:
                strings.extend(pair)
    strings.extend(ssm_arch_q56.texts())
    if len(set(strings)) != len(strings) or set(strings) & set(texts(list(panel()))):
        raise ValueError("overlap with earlier transfer or duplicate")
    return sorted(strings, key=digest)


def design(records):
    obs = inventory(records)
    return {
        "model": "@cf/baai/bge-m3",
        "pooling": "cls",
        "width": 1024,
        "rows": len(obs),
        "ordered_hash": digest("\n".join(obs)),
        "blocks": len(records),
        "q56": len(ssm_arch_q56.texts()),
        "anchors": digest(
            "\n".join(t for r in records for p in r["anchors"] for t in p)
        ),
    }


def prepare(folder):
    records = list(generate())
    save(folder / "design.json", design(records))
    save(folder / "panels.json", records)
    batches(folder, "arch", inventory(records))


if __name__ == "__main__":
    import sys

    prepare(Path(sys.argv[1]))
