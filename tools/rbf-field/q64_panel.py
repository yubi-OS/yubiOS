"""Fresh Q64 reports, ordered reversals and evidence-free input collection."""

from itertools import product
from random import Random

import q58_ledger
import q61_boundary
import q61_modifier
import q62_context
import q63_identity
from q53_data import HERE, load, save, sha
from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST
from q55_freeze import digest
from q55b_generate import PART
from q60_crop import screen
from q61_sources import carrier
from q62_panel import pair
from q62_reference import ROOT as PRIOR
from q62_reference import references

ROOT = PRIOR.parent / "q64"
PROSE = HERE / "q64_prose.json"
PANELS = ("dispatch", "minutes")


def generate():
    rng = Random(640342)
    for group, panel in enumerate(PANELS):
        for block in range(16):
            people = pair(group, block)
            verbs = rng.sample(list(PAST), 6)
            items = rng.sample(ITEMS, 4)
            counts = rng.sample(NUMBERS, 4)
            for form, neg, flip in product(range(4), (False, True), (False, True)):
                v, w = verbs[form], verbs[(form + 3) % 6]
                a, b = people[::-1] if flip else people
                n, t = counts[form], items[form]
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
                        f"By closing time we had confirmation that {a} {active} {n} {t} to {b}.",
                        f"One detail is beyond dispute. {b} was {passive} {n} {t} by {a}.",
                        f"The courier's final entry settles the matter. To {b}, {a} {active} {n} {t}.",
                        f"Here is what the signed slip establishes. {n} {t} were {passive} to {b} by {a}.",
                    )
                    if not group
                    else (
                        f"After a recount the chair established that {a} {active} {b} {n} {t}.",
                        f"Of the items under discussion, {n} {t} were {passive} by {a} to {b}.",
                        f"We can now put it on record that {a}, acting for the club, {active} {n} {t} to {b}.",
                        f"The minutes leave no doubt on one point. {b} was indeed {passive} {n} {t} by {a}.",
                    )
                )
                for noise in ("clean", "yes", "no"):
                    alt = ("not " if noise == "no" else "") + f"to {w} the {t}"
                    extra = (
                        f"A suggestion {alt} had been set aside."
                        if not group
                        else f"The motion {alt} never came to a vote."
                    )
                    body = core[form]
                    before = (form + block) % 2 == 0
                    if noise != "clean":
                        body = extra + " " + body if before else body + " " + extra
                    yield {
                        "id": f"{panel}-{block}-{form}-{int(neg)}-{int(flip)}-{noise}",
                        "type": panel,
                        "block": block,
                        "form": form,
                        "noise": noise,
                        "position": "first" if before else "last",
                        "text": body,
                        "facts": [f],
                    }

    yield from load(PROSE)
    for i in range(64):
        a, b = pair(3, i // 4)
        if i % 2:
            a, b = b, a
        v = list(PAST)[(i // 4) % 6]
        n = 2 + (i // 4) % 10
        t = ITEMS[(i // 4 + 3) % 10]
        neg = bool(i % 4 >= 2)
        verb = "did not " + v if neg else PAST[v]
        text = f"On Tuesday morning at North, {a} {verb} exactly {n} {t} to {b}."
        f = {
            "actor": a,
            "recipient": b,
            "verb": v,
            "count": n,
            "item": t,
            "negative": neg,
        }
        if not q58_ledger.verify(text, f)["unique"]:
            raise ValueError("literal challenge grammar")
        yield {"id": f"l{i:02}", "type": "literal", "text": text, "facts": [f]}


def models():
    return q61_modifier.fit(), q62_context.fit()


def spans(text, fitted):
    boundary, scope = fitted
    cuts = q61_boundary.spans(boundary, text)
    mentions = q62_context.infer(scope, text)["mentions"]
    identity = q63_identity.predict(text, mentions)
    # Require source commitment. Prefer the learned boundary when it
    # overlaps exactly one asserted core and covers both its endpoints.
    accepted = []
    for m in mentions:
        if m["scope"] != "asserted":
            continue
        a, b = m["span"]
        cover = [
            (c, d)
            for c, d in cuts
            if c <= a
            and b <= d
            and sum(c < m2["span"][1] and d > m2["span"][0] for m2 in mentions) == 1
        ]
        c, d = cover[0] if len(cover) == 1 else (a, b)
        accepted.append([c, d])
    return {
        "boundary": [list(i) for i in cuts],
        "mentions": mentions,
        "identity": identity,
        "accepted": accepted,
    }


def prepare(folder):
    rows = list(generate())
    texts = {r["text"] for r in rows}
    if len(texts) != len(rows) or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate report")
    audit = screen(texts)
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
    audit["overlap"]["additional"] = len(
        texts.intersection(r["text"] if isinstance(r, dict) else r for r in archive)
    )
    if any(audit["overlap"].values()):
        raise ValueError(audit["overlap"])
    trained = {
        frozenset([r["gold"]["actor"], r["gold"]["recipient"]])
        for r in load(ROOT.parent / "q63/panel.json")
    }
    if any(
        frozenset([r["facts"][0]["actor"], r["facts"][0]["recipient"]]) in trained
        for r in rows
        if r["type"] in PANELS
    ):
        raise ValueError("gate training pair overlap")
    fitted = models()
    cuts = {r["id"]: spans(r["text"], fitted) for r in rows}
    for r in rows:
        c = cuts[r["id"]]
        for a, b in c["accepted"] + c["boundary"]:
            texts.add(carrier(r["text"], a, b))
    keys = sorted(texts, key=digest)
    batches(folder, "source", keys)
    save(folder / "cuts.json", cuts)
    audit.update(
        rows=len(rows),
        keys=len(keys),
        inputs=digest("\n".join(keys)),
        prose=sha(PROSE),
        reports=digest("\n".join(r["text"] for r in rows)),
        cuts=sha(folder / "cuts.json"),
        boundary=q61_boundary.receipt(fitted[0]),
        scope=q62_context.receipt(fitted[1]),
    )
    save(folder / "design.json", audit)
    return audit
