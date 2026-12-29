"""Q65d. Independent matched evidence and transfer panels. No reader outputs."""

from collections import Counter
from random import Random

import q64_panel
import q64b_bind
import q65c_confirm_panel as joint
import q65c_final_panel as prior
from q53_data import load, save, sha
from q55_data import batches
from q55_frames import PAST
from q55_freeze import digest
from q55b_generate import PART, phrase
from q60_crop import screen
from q61_sources import carrier
from q64b_panel import accepted
from q65_panel import FAMILIES, signature

ROOT = prior.ROOT.parents[1] / "q65d"
SIZES = joint.SIZES
SEED = 6507342
ARCHIVES = (*prior.ARCHIVES, "final.json", "attribution.json", "warrants.json")


def history(folder):
    old, seen = prior.history(folder)
    previous = load(folder / "final.json")
    for r in load(folder / "attribution.json"):
        old.update([r["uncertain"], r["asserted"]])
        seen.add(signature(r["fact"]))
    return old | {r["text"] for r in previous}, seen | {
        signature(f) for r in previous for f in r["facts"]
    }


def _statement(f, group, form):
    x, y, n, t, v = (f[k] for k in ("actor", "recipient", "count", "item", "verb"))
    active = "did not " + v if f["negative"] else PAST[v]
    part = ("not " if f["negative"] else "") + PART[v]
    return (
        (
            f"{x}, the shift supervisor, {active} {n} {t} to {y}.",
            f"The dispatch log confirms that {y} was {part} {n} {t} by {x}.",
            f"To {y}, {x} {active} the {n} {t} on Friday.",
            f"The {n} {t} were {part} to {y} by {x}, as the register shows.",
        ),
        (
            f"{y} was {part} {n} {t} by {x}, as the records confirm.",
            f"To {y}, {x} {active} {n} {t} on Tuesday.",
            f"{x}, the senior clerk, {active} {y} the {n} {t}.",
            f"The warehouse ledger shows that {n} {t} were {part} by {x} to {y}.",
        ),
    )[FAMILIES.index(group)][form]


def controlled(folder):
    rng = Random(SEED)
    reserved = history(folder)[1]
    reserved.update(signature(x["fact"]) for x in load(folder / "warrants.json"))
    reserved.update(
        signature(f) for x in load(folder / "blind.json") for f in x["facts"]
    )
    previous = load(folder / "final.json")
    fresh = joint._fresh_pairs(
        previous + load(folder / "joint.json") + load(folder / "previous.json"), rng
    )
    slots = {}
    for r in previous:
        if r.get("view") != "clean" or r["flip"] or r["facts"][0]["negative"]:
            continue
        group, k, j = r["type"], r["block"], r["form"]
        g = r["facts"][0]
        new = k % 4 == 1
        a, b = (
            fresh[4 * FAMILIES.index(group) + k // 4]
            if new
            else (g["actor"], g["recipient"])
        )
        fs, other = joint._target(g, a, b, reserved, rng)
        slots[group, k, j] = fs
        before = (j + k // 2) % 2 == 0
        for f in fs:
            stmt = _statement(f, group, j)
            flip = f["actor"] != a
            t = f["item"]
            for view in ("clean", "neutral", "cue"):
                cue = view == "cue"
                proposal = (
                    f"The written request to {other} more {t} {'never' if cue else 'finally'} reached the directors."
                    if group == "request"
                    else f"The council did {'not' if cue else 'also'} review a plan to {other} additional {t}."
                )
                text = (
                    stmt
                    if view == "clean"
                    else " ".join([proposal, stmt] if before else [stmt, proposal])
                )
                yield dict(
                    r,
                    id=f"d-{group}-{k}-{j}-{int(flip)}-{int(f['negative'])}-{view}",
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
            f"Has anyone established whether {clause}?",
            f"There is no evidence that {clause}.",
            f"A rumour circulated that {clause}.",
            f"Imagine that {clause}.",
        )[j]
        yield {"id": f"d-g-{i}", "type": "guard", "text": text, "facts": []}
        styles = ("active", "recipient", "passive", "dative")
        text = (
            phrase(f, styles[j])
            + " The dispatch book also confirms that "
            + phrase(g, styles[(j + 1) % 4])
        )
        yield {"id": f"d-t-{i}", "type": "two", "text": text, "facts": [f, g]}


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
        raise ValueError("invalid Q65d inventory")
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
    challenge = load(folder / "warrants.json")
    claims = {signature(r["fact"]) for r in challenge}
    other = {r[k] for r in challenge for k in ("uncertain", "asserted", "unrelated")}
    current = {signature(f) for r in data for f in r["facts"]}
    if (
        len(other) != 144
        or len(claims) != 48
        or other & (texts | past)
        or current & seen
        or claims & (current | seen)
    ):
        raise ValueError("challenge overlap or stale target")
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
    import q65c_source
    import q65d_source as reader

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
            "reader": {**q65c_source.receipt(model), "reader": "q65d"},
            "source_code": sha(reader.__file__),
        },
    )
