"""Q65c confirmation. Freeze inputs before selecting or scoring.

A new dyad is absent from the four prior *controlled* panels. The vocabulary
is fixed. Exact fact and text overlap use the wider archive including prose.
"""

from collections import Counter
from itertools import combinations, product
from random import Random

import q64_panel
import q64b_bind
import q65_panel
import q65b_panel
import q65c_panel
from q53_data import load, save, sha
from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55_freeze import digest
from q55b_generate import PART, phrase
from q60_crop import screen
from q61_sources import carrier
from q64b_panel import accepted
from q65_panel import FAMILIES, signature

ROOT = q65c_panel.ROOT / "confirmation"
SIZES = q65c_panel.SIZES
SEED = 6505342
ARCHIVES = ("previous.json", "old-evidence.json", "second.json", "third.json")


def history(folder):
    old, seen = q65c_panel.history()
    previous = [row for file in ARCHIVES for row in load(folder / file)]
    return old | {r["text"] for r in previous}, seen | {
        signature(f) for r in previous for f in r["facts"]
    }


def _fresh_pairs(previous, rng):
    previous = (
        previous
        + load(q65_panel.ROOT / "panel.json")
        + load(q65_panel.ROOT / "guarded-panel.json")
        + load(q65b_panel.ROOT / "panel.json")
    )
    pairs = {
        tuple(sorted((f["actor"], f["recipient"])))
        for r in previous
        if r.get("view") == "clean"
        for f in r["facts"]
    }
    unused = [
        pair for pair in combinations(PEOPLE, 2) if tuple(sorted(pair)) not in pairs
    ]
    return rng.sample(unused, 8)


def _target(g, a, b, reserved, rng):
    verbs = rng.sample(list(PAST), len(PAST))
    # Try the original payload first, then change the count before the noun.
    counts = [g["count"], *(n for n in NUMBERS if n != g["count"])]
    items = [g["item"], *(t for t in ITEMS if t != g["item"])]
    for t, n in product(items, counts):
        for v in verbs:
            if v == g["verb"]:
                continue
            quartet = [
                dict(
                    g,
                    actor=b if flip else a,
                    recipient=a if flip else b,
                    verb=v,
                    negative=neg,
                    count=n,
                    item=t,
                )
                for flip, neg in product((False, True), repeat=2)
            ]
            if all(signature(f) not in reserved for f in quartet):
                reserved.update(map(signature, quartet))
                return quartet, next(x for x in verbs if x != v)
    raise ValueError("no unused confirmation target")


def _statement(f, group, form):
    x, y, n, t, v = (f[k] for k in ("actor", "recipient", "count", "item", "verb"))
    active = "did not " + v if f["negative"] else PAST[v]
    part = ("not " if f["negative"] else "") + PART[v]
    return (
        (
            f"{x}, the warehouse supervisor, {active} {n} {t} to {y}.",
            f"{y} was {part} {n} {t} by {x}, as the audit confirms.",
            f"To {y}, {x} {active} the {n} {t}.",
            f"The signed receipt shows that {n} {t} were {part} to {y} by {x}.",
        ),
        (
            f"The final audit established that {y} was {part} {n} {t} by {x}.",
            f"To {y}, {x} {active} {n} {t}, as the records show.",
            f"{x}, the district coordinator, {active} {y} the {n} {t}.",
            f"The revised register confirms that {n} {t} were {part} by {x} to {y}.",
        ),
    )[FAMILIES.index(group)][form]


def controlled(folder):
    rng = Random(SEED)
    reserved = history(folder)[1]
    previous = load(folder / "previous.json")
    fresh = _fresh_pairs(previous, rng)
    slots = {}
    for r in previous:
        if r.get("view") != "clean" or r["flip"] or r["facts"][0]["negative"]:
            continue
        group, k, j = r["type"], r["block"], r["form"]
        g = r["facts"][0]
        new = k % 4 == 2
        a, b = (
            fresh[4 * FAMILIES.index(group) + k // 4]
            if new
            else (g["actor"], g["recipient"])
        )
        fs, other = _target(g, a, b, reserved, rng)
        slots[group, k, j] = fs
        before = (j + k // 2) % 2 == 0
        for f in fs:
            stmt = _statement(f, group, j)
            flip = f["actor"] != a
            t = f["item"]
            for view in ("clean", "neutral", "cue"):
                cue = view == "cue"
                proposal = (
                    f"The request to {other} extra {t} {'never' if cue else 'eventually'} reached the review board."
                    if group == "request"
                    else f"The committee did {'not' if cue else 'also'} discuss a proposal to {other} more {t}."
                )
                text = (
                    stmt
                    if view == "clean"
                    else " ".join([proposal, stmt] if before else [stmt, proposal])
                )
                yield dict(
                    r,
                    id=f"cc-{group}-{k}-{j}-{int(flip)}-{int(f['negative'])}-{view}",
                    text=text,
                    view=view,
                    flip=flip,
                    before=before,
                    facts=[f],
                    new_dyad=new,
                )
    for i, ((family, k, j), fs) in enumerate(slots.items()):
        pos = (k + j) % 4
        f = fs[pos]
        g = slots[family, k, (j + 1) % 4][3 - pos]
        clause = phrase(f)[:-1]
        text = (
            f"Could it be that {clause}?",
            f"It remains uncertain whether {clause}.",
            f"An unverified claim holds that {clause}.",
            f"Imagine for a moment that {clause}.",
        )[j]
        yield {"id": f"cc-g-{i}", "type": "guard", "text": text, "facts": []}
        styles = ("recipient", "dative", "active", "passive")
        text = (
            phrase(f, styles[j])
            + " The audit also confirms that "
            + phrase(g, styles[(j + 1) % 4])
        )
        yield {"id": f"cc-t-{i}", "type": "two", "text": text, "facts": [f, g]}


def rows(folder):
    return list(controlled(folder)) + load(folder / "blind.json")


def inventory(folder):
    data = rows(folder)
    texts = {r["text"] for r in data}
    counts = Counter(r["type"] for r in data)
    if (
        counts != SIZES
        or len(texts) != len(data)
        or len({r["id"] for r in data}) != len(data)
    ):
        raise ValueError("invalid Q65c confirmation inventory")
    if Counter(r["competition"] for r in data if r["type"] == "single") != {
        True: 48,
        False: 48,
    }:
        raise ValueError("unbalanced authored competition")
    past, seen = history(folder)
    report = screen(texts)
    report["overlap"]["recent"] = len(past & texts)
    if any(report["overlap"].values()):
        raise ValueError(report["overlap"])
    keys = sorted(texts, key=digest)
    batches(folder, "source", keys)
    save(folder / "panel.json", data)
    report.update(
        counts=counts,
        seed=SEED,
        archive={name: sha(folder / name) for name in ARCHIVES},
        prose=sha(folder / "blind.json"),
        panel=sha(folder / "panel.json"),
        inputs=digest("\n".join(keys)),
        repeated_reports=Counter(
            r["type"] for r in data if any(signature(f) in seen for f in r["facts"])
        ),
    )
    save(folder / "inventory.json", report)


def prepare(folder):
    import q65c_evidence as reader
    import q65c_source

    base, prior, model = q64_panel.models(), q64b_bind.fit(), reader.fit()
    texts = {r["text"] for r in rows(folder)}
    if texts.intersection(q65c_source.train_texts()):
        raise ValueError("training overlap")
    spans = set()
    cuts = {}
    for t in sorted(texts, key=digest):
        old = q64_panel.spans(t, base)["accepted"]
        prev = q64b_bind.infer(prior, t)
        current = reader.infer(model, t)
        cuts[digest(t)] = {"old": old, "prior": prev, "trace": current}
        for a, b in old + [m["span"] for m in accepted(prev) + accepted(current)]:
            if not 0 <= a < b <= len(t):
                raise ValueError("bad span")
            spans.add(carrier(t, a, b))
    inputs = sorted(spans - texts, key=digest)
    batches(folder, "span", inputs)
    save(folder / "cuts.json", cuts)
    save(
        folder / "design.json",
        {
            "cuts": sha(folder / "cuts.json"),
            "spans": len(inputs),
            "span_inputs": digest("\n".join(inputs)),
            "reader": {**q65c_source.receipt(model), "reader": "q65c-evidence"},
            "source_code": sha(reader.__file__),
        },
    )
