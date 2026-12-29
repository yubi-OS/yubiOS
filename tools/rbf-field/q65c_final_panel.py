"""Q65c final panel with fixed families and a further rotation of dyads.

Keep the registered four-way direction and polarity contrasts. New pairs
exclude all five controlled inventories, while text and fact checks also
include earlier authored reports and evidence controls.
"""

from collections import Counter
from random import Random

import q64_panel
import q64b_bind
import q65c_confirm_panel as joint
import q65c_panel
from q53_data import load, save, sha
from q55_data import batches
from q55_frames import PAST
from q55_freeze import digest
from q55b_generate import PART, phrase
from q60_crop import screen
from q61_sources import carrier
from q64b_panel import accepted
from q65_panel import FAMILIES, signature

ROOT = q65c_panel.ROOT / "final"
SIZES = joint.SIZES
SEED = 6506342
ARCHIVES = (*joint.ARCHIVES, "joint.json")


def history(folder):
    old, seen = joint.history(folder)
    previous = load(folder / "joint.json")
    return old | {r["text"] for r in previous}, seen | {
        signature(f) for r in previous for f in r["facts"]
    }


def _statement(f, group, form):
    x, y, n, t, v = (f[k] for k in ("actor", "recipient", "count", "item", "verb"))
    active = "did not " + v if f["negative"] else PAST[v]
    part = ("not " if f["negative"] else "") + PART[v]
    return (
        (
            f"The audit confirms that {n} {t} were {part} to {y} by {x}.",
            f"To {y}, {x} {active} {n} {t}, as the register confirms.",
            f"{x}, the branch manager, {active} {y} {n} {t}.",
            f"The signed ledger establishes that {y} was {part} {n} {t} by {x}.",
        ),
        (
            f"{x}, the stockroom attendant, {active} {n} {t} to {y}.",
            f"As the receipts show, {n} {t} were {part} by {x} to {y}.",
            f"{y} was {part} the {n} {t} by {x}, as the ledger shows.",
            f"To {y}, {x} {active} those {n} {t}.",
        ),
    )[FAMILIES.index(group)][form]


def controlled(folder):
    rng = Random(SEED)
    reserved = history(folder)[1]
    previous = load(folder / "joint.json")
    fresh = joint._fresh_pairs(previous + load(folder / "previous.json"), rng)
    slots = {}
    for r in previous:
        if r.get("view") != "clean" or r["flip"] or r["facts"][0]["negative"]:
            continue
        group, k, j = r["type"], r["block"], r["form"]
        g = r["facts"][0]
        new = k % 4 == 0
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
                    f"A written request to {other} more {t} {'never' if cue else 'finally'} reached the council."
                    if group == "request"
                    else f"The board did {'not' if cue else 'also'} consider a motion to {other} additional {t}."
                )
                text = (
                    stmt
                    if view == "clean"
                    else " ".join([proposal, stmt] if before else [stmt, proposal])
                )
                yield dict(
                    r,
                    id=f"cf-{group}-{k}-{j}-{int(flip)}-{int(f['negative'])}-{view}",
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
            f"Is it true that {clause}?",
            f"There is no proof that {clause}.",
            f"An unconfirmed report suggests that {clause}.",
            f"Suppose for a moment that {clause}.",
        )[j]
        yield {"id": f"cf-g-{i}", "type": "guard", "text": text, "facts": []}
        styles = ("active", "recipient", "passive", "dative")
        text = (
            phrase(f, styles[j])
            + " A separate ledger entry confirms that "
            + phrase(g, styles[(j + 1) % 4])
        )
        yield {"id": f"cf-t-{i}", "type": "two", "text": text, "facts": [f, g]}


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
        raise ValueError("invalid Q65c final inventory")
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
