"""Prospective Q64b panel. Counterbalance target direction and sentence polarity."""

import json
from collections import Counter
from itertools import combinations, product
from random import Random

import q64_panel as prior
from q53_data import HERE, load, save, sha
from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE, fact, reference
from q55_freeze import digest
from q55b_generate import PART, phrase
from q60_crop import screen
from q61_sources import carrier
from q62_reference import references

ROOT = prior.ROOT.parent / "q64b"
PROSE = HERE / "q64b_prose.json"
PANELS = ("never", "not")
BLIND = ("single", "dual", "empty", "open")


def dyad(f):
    return frozenset((f["actor"], f["recipient"]))


def fixture():
    rng = Random(6402342)
    used = {dyad(r["gold"]) for r in load(ROOT.parent / "q63/panel.json")}
    used.update(
        dyad(f)
        for r in prior.generate()
        if r["type"] in prior.PANELS
        for f in r["facts"]
    )
    available = [p for p in combinations(PEOPLE, 2) if frozenset(p) not in used]
    cross = [p for p in available if (p[0] in PEOPLE[:8]) != (p[1] in PEOPLE[:8])]
    same = [p for p in available if p not in cross]
    rng.shuffle(cross)
    rng.shuffle(same)
    pairs = [p for z in zip(cross, same) for p in z]
    if len(pairs) != 32:
        raise ValueError("pair roster changed")
    for i, (left, right) in enumerate(pairs):
        group, block = divmod(i, 16)
        panel = PANELS[group]
        verbs = rng.sample(list(PAST), 6)
        items = rng.sample(ITEMS, 4)
        nums = rng.sample(NUMBERS, 4)
        for form, neg, flip in product(range(4), (False, True), (False, True)):
            a, b = (right, left) if flip else (left, right)
            n, t, v, w = nums[form], items[form], verbs[form], verbs[(form + 2) % 6]
            f = {
                "actor": a,
                "recipient": b,
                "verb": v,
                "count": n,
                "item": t,
                "negative": neg,
            }
            active = "did not " + v if neg else PAST[v]
            passive = ("not " if neg else "") + PART[v]
            core = (
                (
                    f"According to the depot log, {a} {active} {n} {t} to {b}.",
                    f"On the evening shift {b} was {passive} {n} {t} by {a}.",
                    f"For the spring fair, {a} {active} {b} {n} {t}.",
                    f"The final tally shows that {n} {t} were {passive} to {b} by {a}.",
                )
                if not group
                else (
                    f"Before the hall closed, {n} {t} were {passive} by {a} to {b}.",
                    f"On that occasion {a}, the duty clerk, {active} {n} {t} to {b}.",
                    f"To {b}, {a} {active} {n} {t} after the rehearsal.",
                    f"As the register makes clear, {b} was {passive} {n} {t} by {a}.",
                )
            )[form]
            before = (block + form) % 2 == 0
            key = f"{panel}-{block}-{form}-{int(neg)}-{int(flip)}"
            for view in ("clean", "cue", "neutral"):
                token = panel if view == "cue" else ("almost", "widely")[group]
                other = (
                    f"A request to {w} the spare {t} {token} reached the office."
                    if not group
                    else f"The proposal to {w} the extra {t} was {token} circulated."
                )
                text = (
                    core
                    if view == "clean"
                    else " ".join((other, core) if before else (core, other))
                )
                yield {
                    "id": key + "-" + view,
                    "type": panel,
                    "block": block,
                    "form": form,
                    "before": before,
                    "flip": flip,
                    "view": view,
                    "text": text,
                    "facts": [f],
                }
        for j in range(4):
            a, b = (left, right) if j % 2 == 0 else (right, left)
            f = {
                "actor": a,
                "recipient": b,
                "verb": verbs[j],
                "count": nums[j],
                "item": items[j],
                "negative": bool(i % 2),
            }
            statement = phrase(f)[:-1]
            guard = (
                f"We could not confirm whether {statement}.",
                f"Has anyone checked whether {statement}?",
                f"The unverified rumor was that {statement}.",
                f"If {statement}, the ledger will need a correction.",
            )[j]
            yield {
                "id": f"guard-{i}-{j}",
                "type": "guard",
                "form": j,
                "text": guard,
                "facts": [],
            }
            g = {
                "actor": b,
                "recipient": a,
                "verb": verbs[j + 1],
                "count": nums[(j + 1) % 4],
                "item": items[(j + 1) % 4],
                "negative": not f["negative"],
            }
            first = phrase(f, ("active", "passive", "dative", "recipient")[j])
            last = phrase(g, ("passive", "active", "recipient", "dative")[j])
            sep = (". ", "; ", ". Later, ", " but ")[j]
            yield {
                "id": f"two-{i}-{j}",
                "type": "two",
                "form": j,
                "text": first[:-1] + sep + last,
                "facts": [f, g],
            }


def rows():
    return list(fixture()) + load(PROSE)


def inventory(folder):
    data = rows()
    texts = {r["text"] for r in data}
    counts = Counter(r["type"] for r in data)
    if (
        len(texts) != len(data)
        or len({r["id"] for r in data}) != len(data)
        or counts
        != {
            "never": 768,
            "not": 768,
            "guard": 128,
            "two": 128,
            "single": 40,
            "dual": 16,
            "empty": 16,
            "open": 8,
        }
    ):
        raise ValueError((counts, len(texts)))
    report = screen(texts)
    archive = references()
    for name in (
        "q60/validation",
        "q61",
        "q61/modifier",
        "q62",
        "q62/placement",
        "q62/modifier",
        "q63",
        "q63/order",
    ):
        archive += (
            load(ROOT.parent / name / "panel.json")
            if name != "q63/order"
            else list(load(ROOT.parent / "q63/order.json").values())
        )
    archive += list(prior.generate())
    prior_text = {r["text"] if isinstance(r, dict) else r for r in archive}
    prior_text.update(
        t.replace(" never ", " almost ") for t in list(prior_text) if " never " in t
    )
    report["overlap"]["later"] = len(texts & prior_text)
    if any(report["overlap"].values()):
        raise ValueError(report["overlap"])
    seen = (
        [fact(s) for s in reference()]
        + [f for r in prior.generate() for f in r["facts"]]
        + [r["gold"] for r in archive if isinstance(r, dict) and "gold" in r]
    )
    repeats = Counter(r["type"] for r in data if any(f in seen for f in r["facts"]))
    keys = sorted(texts, key=digest)
    batches(folder, "source", keys)
    report.update(
        counts=dict(counts),
        prose=sha(PROSE),
        ordered=digest(json.dumps(data, sort_keys=True)),
        inputs=digest("\n".join(keys)),
        repeated_fact_reports=dict(repeats),
    )
    save(folder / "inventory.json", report)
    return report


def accepted(trace):
    return [m for m in trace if m["scope"] == "asserted" and m["frame"] is not None]


def prepare(folder):
    import q64b_bind as binder

    model = binder.fit()
    fitted = prior.models()
    data = rows()
    texts = {r["text"] for r in data}
    if texts.intersection(binder.train_texts()):
        raise ValueError("binder training overlap")
    keys = set()
    cuts = {}
    for text in sorted(texts, key=digest):
        old = prior.spans(text, fitted)["accepted"]
        trace = binder.infer(model, text)
        cuts[digest(text)] = {"old": old, "trace": trace}
        for a, b in old + [m["span"] for m in accepted(trace)]:
            if not 0 <= a < b <= len(text):
                raise ValueError("bad offset")
            keys.add(carrier(text, a, b))
    spans = sorted(keys - texts, key=digest)
    batches(folder, "span", spans)
    save(folder / "cuts.json", cuts)
    info = {
        "binder": {
            k: v
            for k, v in binder.receipt(model).items()
            if k in ("training_sha256", "seed", "ridge", "rows")
        },
        "overlap": 0,
        "cuts": sha(folder / "cuts.json"),
        "span_inputs": digest("\n".join(spans)),
        "spans": len(spans),
    }
    save(folder / "design.json", info)
    return info
