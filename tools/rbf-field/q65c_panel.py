"""Q65c prospective families with paired competition and an independent prose test."""

from collections import Counter
from functools import lru_cache
from itertools import combinations, product
from random import Random

import q64_panel
import q64b_bind
import q65_panel
import q65b_panel
from q53_data import load, save, sha
from q55_data import batches
from q55_frames import PAST, PEOPLE
from q55_freeze import digest
from q55b_generate import PART, phrase
from q60_crop import screen
from q61_sources import carrier
from q64b_panel import accepted
from q65_panel import FAMILIES, signature

ROOT = q65_panel.ROOT.parent / "q65c"
SIZES = q65b_panel.SIZES


@lru_cache(maxsize=1)
def history():
    old, seen = q65b_panel.history()
    previous = load(q65b_panel.ROOT / "panel.json")
    return old | {r["text"] for r in previous}, seen | {
        signature(f) for r in previous for f in r["facts"]
    }


def controlled():
    rng = Random(6504342)
    reserved = history()[1].copy()
    seeds = [
        r
        for r in load(q65b_panel.ROOT / "panel.json")
        if r.get("view") == "clean" and not r["flip"] and not r["facts"][0]["negative"]
    ]
    pairs = {
        tuple(sorted((r["facts"][0]["actor"], r["facts"][0]["recipient"])))
        for r in seeds
        + load(q65_panel.ROOT / "panel.json")
        + load(q65_panel.ROOT / "guarded-panel.json")
        if r.get("view") == "clean"
    }
    unused = [
        pair for pair in combinations(PEOPLE, 2) if tuple(sorted(pair)) not in pairs
    ]
    fresh = rng.sample(unused, 8)
    slots = {}
    for r in seeds:
        group, k, j = r["type"], r["block"], r["form"]
        g = r["facts"][0]
        new = k % 4 == 1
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
                    f"{x}, the duty officer, {act} {n} {t} to {y}.",
                    f"The inventory shows that {y} was {part} {n} {t} by {x}.",
                    f"To {y}, {x} {act} a total of {n} {t}.",
                    f"According to the register, {n} {t} were {part} by {x} to {y}.",
                ),
                (
                    f"The records establish that {n} {t} were {part} to {y} by {x}.",
                    f"To {y}, {x} {act} {n} {t}, according to the clerk.",
                    f"{x}, a member of the staff, {act} {y} {n} {t}.",
                    f"The final log confirms that {y} was {part} {n} {t} by {x}.",
                ),
            )[FAMILIES.index(group)][j]
            before = (j + k // 2) % 2 == 0
            for view in ("clean", "neutral", "cue"):
                cue = view == "cue"
                proposal = (
                    f"The motion to {other} extra {t} {'never' if cue else 'eventually'} went to a vote."
                    if group == "request"
                    else f"The agenda did {'not' if cue else 'also'} include a plan to {other} more {t}."
                )
                text = (
                    stmt
                    if view == "clean"
                    else " ".join([proposal, stmt] if before else [stmt, proposal])
                )
                yield dict(
                    r,
                    id=f"c-{group}-{k}-{j}-{int(x != a)}-{int(neg)}-{view}",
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
            f"Is there proof that {clause}?",
            f"There is some doubt as to whether {clause}.",
            f"One unconfirmed rumour has it that {clause}.",
            f"Suppose for the sake of argument that {clause}.",
        )[j]
        yield {"id": f"c-g-{i}", "type": "guard", "text": text, "facts": []}
        styles = ("dative", "active", "passive", "recipient")
        text = (
            phrase(f, styles[j])
            + " The other entry states that "
            + phrase(g, styles[(j + 1) % 4])
        )
        yield {"id": f"c-t-{i}", "type": "two", "text": text, "facts": [f, g]}


def rows(folder):
    return list(controlled()) + load(folder / "blind.json")


def inventory(folder):
    data = rows(folder)
    texts = {r["text"] for r in data}
    counts = Counter(r["type"] for r in data)
    if (
        counts != SIZES
        or len(texts) != len(data)
        or len({r["id"] for r in data}) != len(data)
    ):
        raise ValueError("invalid Q65c inventory")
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
    keys = sorted(texts, key=digest)
    batches(folder, "source", keys)
    save(folder / "panel.json", data)
    report.update(
        counts=counts,
        prose=sha(folder / "blind.json"),
        panel=sha(folder / "panel.json"),
        inputs=digest("\n".join(keys)),
        repeated_reports=Counter(
            r["type"] for r in data if any(signature(f) in seen for f in r["facts"])
        ),
    )
    save(folder / "inventory.json", report)


def prepare(folder):
    import q65c_source as reader

    base, prior, model = q64_panel.models(), q64b_bind.fit(), reader.fit()
    texts = {r["text"] for r in rows(folder)}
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
            "source_code": sha(q65_panel.PROSE.with_name("q65c_source.py")),
        },
    )
