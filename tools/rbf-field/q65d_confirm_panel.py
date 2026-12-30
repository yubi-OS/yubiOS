"""Fresh Q65d qualification panel. No primary outcomes enter generation.

Retain four matched grammatical forms per family, rotate four of sixteen
dyads per family and require unused direction/polarity quartets. The prose
and warrant inventories are separate inputs frozen by the caller.
"""

from collections import Counter
from random import Random

import q64_panel
import q64b_bind
import q65c_confirm_panel as joint
import q65d_complement as reader
import q65d_panel as primary
from q53_data import load, save, sha
from q55_data import batches
from q55_frames import PAST
from q55_freeze import digest
from q55b_generate import PART, phrase
from q60_crop import screen
from q61_sources import carrier
from q64b_panel import accepted
from q65_panel import FAMILIES, signature

ROOT = primary.ROOT / "confirmation"
SIZES = primary.SIZES
SEED = 6508342
ARCHIVES = (*primary.ARCHIVES, "primary.json", "first-warrants.json")
CONDITIONS = ("uncertain", "asserted", "unrelated")


def history(folder):
    old, seen = primary.history(folder)
    for r in load(folder / "primary.json"):
        old.add(r["text"])
        seen.update(map(signature, r["facts"]))
    for r in load(folder / "first-warrants.json"):
        old.update(r[key] for key in CONDITIONS)
        seen.add(signature(r["fact"]))
    return old, seen


def _statement(f, group, form):
    a, b, n, t, v = (f[k] for k in ("actor", "recipient", "count", "item", "verb"))
    active = "did not " + v if f["negative"] else PAST[v]
    part = ("not " if f["negative"] else "") + PART[v]
    return (
        (
            f"To {b}, {a} {active} those {n} {t} on Thursday.",
            f"The evening register shows that {n} {t} were {part} by {a} to {b}.",
            f"{a}, the depot manager, {active} {b} the {n} {t}.",
            f"{b} was {part} {n} {t} by {a}, as the daybook confirms.",
        ),
        (
            f"{a}, the receiving clerk, {active} the {n} {t} to {b}.",
            f"The closing audit confirms that {b} was {part} {n} {t} by {a}.",
            f"The {n} {t} were {part} to {b} by {a}, as the receipts show.",
            f"To {b}, {a} {active} {n} {t} on Wednesday.",
        ),
    )[FAMILIES.index(group)][form]


def _views(statement, group, other, item, before):
    yield "clean", statement
    for view, adv in (("neutral", ("eventually", "also")), ("cue", ("never", "not"))):
        proposal = (
            f"The request to {other} additional {item} {adv[0]} reached the trustees."
            if group == "request"
            else f"The panel did {adv[1]} examine a proposal to {other} extra {item}."
        )
        yield view, " ".join((proposal, statement) if before else (statement, proposal))


def controlled(
    folder,
    *,
    seed=SEED,
    history_fn=history,
    previous_file="primary.json",
    extra_history=(),
    statements=_statement,
    views=_views,
    rotation=2,
    guard_fn=None,
    prefix="dc",
    bridge=" The closing register also shows that ",
):
    rng = Random(seed)
    reserved = history_fn(folder)[1]
    reserved.update(signature(x["fact"]) for x in load(folder / "warrants.json"))
    reserved.update(
        signature(f) for r in load(folder / "blind.json") for f in r["facts"]
    )
    previous = load(folder / previous_file)
    earlier = [
        r
        for file in ("final.json", "joint.json", "previous.json")
        for r in load(folder / file)
    ]
    if previous_file != "primary.json":
        earlier.extend(load(folder / "primary.json"))
    if previous_file == "recovery.json":
        earlier.extend(load(folder / "confirmation.json"))
    for filename in extra_history:
        earlier.extend(load(folder / filename))
    fresh = joint._fresh_pairs(previous + earlier, rng)
    slots = {}
    for r in previous:
        if r.get("view") != "clean" or r["flip"] or r["facts"][0]["negative"]:
            continue
        family, k, j = r["type"], r["block"], r["form"]
        g = r["facts"][0]
        new = k % 4 == rotation
        a, b = (
            fresh[4 * FAMILIES.index(family) + k // 4]
            if new
            else (g["actor"], g["recipient"])
        )
        quartet, other = joint._target(g, a, b, reserved, rng)
        slots[family, k, j] = quartet
        before = (j + k // 2) % 2 == 1
        for f in quartet:
            statement = statements(f, family, j)
            flip = f["actor"] != a
            for view, text in views(statement, family, other, f["item"], before):
                yield dict(
                    r,
                    id=f"{prefix}-{family}-{k}-{j}-{int(flip)}-{int(f['negative'])}-{view}",
                    text=text,
                    view=view,
                    flip=flip,
                    before=before,
                    facts=[f],
                    new_dyad=new,
                )
    styles = ("passive", "active", "dative", "recipient")
    for i, ((family, k, j), quartet) in enumerate(slots.items()):
        pos = (k + j) % 4
        f = quartet[pos]
        g = slots[family, k, (j + 1) % 4][3 - pos]
        clause = phrase(f)[:-1]
        guard = (
            guard_fn(clause, j)
            if guard_fn
            else (
                f"Can the archivist confirm whether {clause}?",
                f"The investigators found no evidence that {clause}.",
                f"The caretaker suspects that {clause}.",
                f"Suppose for a moment that {clause}.",
            )[j]
        )
        yield {"id": f"{prefix}-g-{i}", "type": "guard", "text": guard, "facts": []}
        two = phrase(f, styles[j]) + bridge + phrase(g, styles[(j + 1) % 4])
        yield {"id": f"{prefix}-t-{i}", "type": "two", "text": two, "facts": [f, g]}


def rows(folder):
    return list(controlled(folder)) + load(folder / "blind.json")


def inventory(
    folder, *, make_rows=rows, history_fn=history, archives=ARCHIVES, seed=SEED
):
    data = make_rows(folder)
    texts = {r["text"] for r in data}
    counts = Counter(r["type"] for r in data)
    if (
        counts != SIZES
        or len(texts) != len(data)
        or len({r["id"] for r in data}) != len(data)
    ):
        raise ValueError("invalid confirmation inventory")
    if Counter(r["competition"] for r in data if r["type"] == "single") != {
        True: 48,
        False: 48,
    }:
        raise ValueError("unbalanced authored competition")
    past, seen = history_fn(folder)
    report = screen(texts)
    report["overlap"]["recent"] = len(past & texts)
    training = set(reader.train_texts())
    if any(report["overlap"].values()) or training & texts:
        raise ValueError("overlapping confirmation text")
    challenge = load(folder / "warrants.json")
    claims = {signature(r["fact"]) for r in challenge}
    other = {r[k] for r in challenge for k in CONDITIONS}
    current = {signature(f) for r in data for f in r["facts"]}
    if (
        len(challenge) != 48
        or len(other) != 144
        or len(claims) != 48
        or other & (texts | past | training)
        or current & seen
        or claims & (current | seen)
    ):
        raise ValueError("challenge overlap or stale target")
    keys = sorted(texts, key=digest)
    batches(folder, "source", keys)
    save(folder / "panel.json", data)
    report.update(
        counts=counts,
        seed=seed,
        archive={name: sha(folder / name) for name in archives},
        prose=sha(folder / "blind.json"),
        panel=sha(folder / "panel.json"),
        inputs=digest("\n".join(keys)),
        repeated_reports={},
    )
    save(folder / "inventory.json", report)


def prepare(folder, *, make_rows=rows, source=reader):
    base, prior, model = q64_panel.models(), q64b_bind.fit(), source.fit()
    texts = {r["text"] for r in make_rows(folder)}
    if texts.intersection(source.train_texts()):
        raise ValueError("training overlap")
    spans, cuts = set(), {}
    for t in sorted(texts, key=digest):
        old = q64_panel.spans(t, base)["accepted"]
        prev = q64b_bind.infer(prior, t)
        current = source.infer(model, t)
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
            "reader": source.receipt(model),
            "source_code": sha(source.__file__),
        },
    )
