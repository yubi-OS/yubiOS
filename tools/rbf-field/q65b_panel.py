"""Q65b prospective families with paired competition and an independent prose test."""

from collections import Counter
from functools import lru_cache
from itertools import combinations, product
from random import Random

import q64_panel
import q64b_bind
import q65_panel
from q53_data import load, save, sha
from q55_data import batches
from q55_frames import PAST, PEOPLE
from q55_freeze import digest
from q55b_generate import PART, phrase
from q60_crop import screen
from q61_sources import carrier
from q64b_panel import accepted
from q65_panel import FAMILIES, signature

ROOT = q65_panel.ROOT.parent / "q65b"
PROSE = q65_panel.PROSE.with_name("q65b_prose.json")
SIZES = {
    "request": 768,
    "agenda": 768,
    "guard": 128,
    "two": 128,
    "single": 96,
    "dual": 16,
    "empty": 48,
    "open": 8,
}


@lru_cache(maxsize=1)
def history():
    old, seen = q65_panel.history()
    previous = load(q65_panel.ROOT / "panel.json") + load(
        q65_panel.ROOT / "guarded-panel.json"
    )
    other = load(PROSE.with_name("q65_scope_cases.json"))
    return old | {r["text"] for r in previous + other}, seen | {
        signature(f) for r in previous for f in r["facts"]
    }


def controlled():
    rng = Random(6503342)
    reserved = history()[1].copy()
    seeds = [
        r
        for r in q65_panel.fixture()
        if r.get("view") == "clean" and not r["flip"] and not r["facts"][0]["negative"]
    ]
    pairs = {
        tuple(sorted((r["facts"][0]["actor"], r["facts"][0]["recipient"])))
        for r in seeds
    }
    unused = [
        pair for pair in combinations(PEOPLE, 2) if tuple(sorted(pair)) not in pairs
    ]
    fresh = rng.sample(unused, 8)
    slots = {}
    for r in seeds:
        group, k, j = r["type"], r["block"], r["form"]
        g = r["facts"][0]
        new = k % 4 == 3
        a, b = (
            fresh[4 * FAMILIES.index(group) + k // 4]
            if new
            else (g["actor"], g["recipient"])
        )
        verbs = rng.sample(list(PAST), 6)
        for v in verbs:
            fs = [
                dict(
                    g,
                    actor=b if flip else a,
                    recipient=a if flip else b,
                    verb=v,
                    negative=neg,
                )
                for flip, neg in product((False, True), repeat=2)
            ]
            if all(signature(x) not in reserved for x in fs):
                break
        else:
            raise ValueError("no unused target")
        reserved.update(map(signature, fs))
        other = next(x for x in verbs if x != v)
        slots[group, k, j] = fs
        for f in fs:
            x, y, n, t, neg = (
                f["actor"],
                f["recipient"],
                f["count"],
                f["item"],
                f["negative"],
            )
            act = "did not " + v if neg else PAST[v]
            part = ("not " if neg else "") + PART[v]
            stmt = (
                (
                    f"The audit established that {x} {act} {n} {t} to {y}.",
                    f"{y} was {part} {n} {t} by {x}, according to the ledger.",
                    f"As the receipts confirm, {x} {act} {y} {n} {t}.",
                    f"The relevant entry states that {n} {t} were {part} by {x} to {y}.",
                ),
                (
                    f"The inspector verified that {n} {t} were {part} to {y} by {x}.",
                    f"{x}, a volunteer at the front desk, {act} {n} {t} to {y}.",
                    f"To {y}, {x} {act} {n} {t} in all.",
                    f"The books show that {y} was {part} {n} {t} by {x}.",
                ),
            )[FAMILIES.index(group)][j]
            before = (j + k // 2) % 2 == 0
            for view in ("clean", "neutral", "cue"):
                cue = view == "cue"
                proposal = (
                    f"The request to {other} more {t} {'never' if cue else 'eventually'} came to a vote."
                    if group == "request"
                    else f"A plan to {other} the surplus {t} was {'not' if cue else 'also'} on the agenda."
                )
                text = (
                    stmt
                    if view == "clean"
                    else " ".join([proposal, stmt] if before else [stmt, proposal])
                )
                yield dict(
                    r,
                    id=f"b-{group}-{k}-{j}-{int(x != a)}-{int(neg)}-{view}",
                    text=text,
                    view=view,
                    flip=x != a,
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
            f"Could anyone confirm that {clause}?",
            f"The estimated probability that {clause} is low.",
            f"It is only a rumour that {clause}.",
            f"Imagine for a moment that {clause}.",
        )[j]
        yield {"id": f"b-g-{i}", "type": "guard", "text": text, "facts": []}
        styles = ("dative", "active", "passive", "recipient")
        text = (
            phrase(f, styles[j])
            + " In a separate entry, "
            + phrase(g, styles[(j + 1) % 4])
        )
        yield {"id": f"b-t-{i}", "type": "two", "text": text, "facts": [f, g]}


def rows():
    return list(controlled()) + load(PROSE)


def inventory(folder):
    data = rows()
    texts = {r["text"] for r in data}
    counts = Counter(r["type"] for r in data)
    if (
        counts != SIZES
        or len(texts) != len(data)
        or len({r["id"] for r in data}) != len(data)
    ):
        raise ValueError("invalid Q65b inventory")
    if Counter(r["competition"] for r in data if r["type"] == "single") != {
        True: 48,
        False: 48,
    }:
        raise ValueError("unbalanced authored competition")
    past, seen = history()
    report = screen(texts)
    report["overlap"]["recent"] = len(past & texts)
    if any(report["overlap"].values()):
        raise ValueError(report["overlap"])
    keys = sorted(
        (r["text"] for r in data if r["type"] in (*FAMILIES, "guard", "two")),
        key=digest,
    )
    keys += sorted(texts - set(keys), key=digest)
    batches(folder, "source", keys)
    save(folder / "panel.json", data)
    report.update(
        counts=counts,
        prose=sha(PROSE),
        panel=sha(folder / "panel.json"),
        inputs=digest("\n".join(keys)),
        repeated_reports=Counter(
            r["type"] for r in data if any(signature(f) in seen for f in r["facts"])
        ),
    )
    save(folder / "inventory.json", report)


def prepare(folder):
    import q65b_source as reader

    base, prior, model = q64_panel.models(), q64b_bind.fit(), reader.fit()
    texts = {r["text"] for r in rows()}
    if texts.intersection(reader.train_texts()):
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
            "reader": reader.receipt(model),
            "source_code": sha(PROSE.with_name("q65b_source.py")),
        },
    )
