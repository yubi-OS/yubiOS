"""Matched replication of Q65 using new verbs, contexts and a second prose challenge."""

from collections import Counter
from itertools import product
from random import Random

import q65_panel as primary
from q53_data import load, save, sha
from q55_data import batches
from q55_frames import PAST
from q55_freeze import digest
from q55b_generate import PART, phrase
from q60_crop import screen
from q65_panel import FAMILIES, signature

PROSE = primary.PROSE.with_name("q65_challenge.json")
SIZES = {
    "request": 768,
    "agenda": 768,
    "two": 128,
    "guard": 128,
    "single": 32,
    "dual": 8,
    "empty": 40,
    "open": 8,
}


def generate():
    rng = Random(6502342)
    _, prior = primary.history()
    reserved = prior | {
        signature(f) for r in primary.rows() + load(PROSE) for f in r["facts"]
    }
    slots = {}
    for r in primary.fixture():
        if r.get("view") != "clean" or r["flip"] or r["facts"][0]["negative"]:
            continue
        family, block, j = r["type"], r["block"], r["form"]
        g = r["facts"][0]
        a, b = g["actor"], g["recipient"]
        verbs = rng.sample(list(PAST), 6)
        for v in verbs:
            group = [
                dict(
                    g,
                    actor=b if flip else a,
                    recipient=a if flip else b,
                    verb=v,
                    negative=neg,
                )
                for flip, neg in product((False, True), repeat=2)
            ]
            if all(signature(f) not in reserved for f in group):
                break
        else:
            raise ValueError("no new verb")
        reserved.update(map(signature, group))
        other = next(x for x in verbs if x != v)
        slots[family, block, j] = group
        for f in group:
            n, t, x, y = f["count"], f["item"], f["actor"], f["recipient"]
            neg = f["negative"]
            act = "did not " + v if neg else PAST[v]
            part = ("not " if neg else "") + PART[v]
            stmt = (
                (
                    f"By noon {x} {act} {n} {t} to {y}.",
                    f"The signed register confirms that {y} was {part} {n} {t} by {x}.",
                    f"At the counter, {x} {act} {y} {n} {t}.",
                    f"According to the final tally, {n} {t} were {part} by {x} to {y}.",
                ),
                (
                    f"During the morning session {n} {t} were {part} to {y} by {x}.",
                    f"{x}, the night clerk, {act} {n} {t} to {y} on Monday.",
                    f"To {y}, {x} {act} {n} {t} after lunch.",
                    f"The entry is explicit that {y} was {part} {n} {t} by {x}.",
                ),
            )[FAMILIES.index(family)][j]
            before = (j + block) % 2 == 1
            for view in ("clean", "cue", "neutral"):
                cue = view == "cue"
                extra = (
                    f"A petition to {other} additional {t} {'never' if cue else 'finally'} arrived."
                    if family == "request"
                    else f"The suggestion to {other} spare {t} was {'not' if cue else 'briefly'} considered."
                )
                text = (
                    stmt
                    if view == "clean"
                    else " ".join([extra, stmt] if before else [stmt, extra])
                )
                yield dict(
                    r,
                    id=f"x-{family}-{block}-{j}-{int(x != a)}-{int(neg)}-{view}",
                    text=text,
                    view=view,
                    before=before,
                    flip=x != a,
                    facts=[f],
                )
    for i, ((family, k, j), fs) in enumerate(slots.items()):
        f = fs[(j + k) % 4]
        g = slots[family, k, (j + 1) % 4][3 - (j + k) % 4]
        clause = phrase(f)[:-1]
        text = (
            f"Is it true that {clause}?",
            f"It is conceivable that {clause}.",
            f"There is a possibility that {clause}.",
            f"The rumour that {clause} is unconfirmed.",
        )[j]
        yield {"id": f"x-guard-{i}", "type": "guard", "text": text, "facts": []}
        styles = ("active", "passive", "recipient", "dative")
        text = " ".join(
            [phrase(f, styles[j]), "Later,", phrase(g, styles[(j + 1) % 4])]
        )
        yield {"id": f"x-two-{i}", "type": "two", "text": text, "facts": [f, g]}
        if i < 8:
            verb = "rent" if j % 2 else "donate"
            f = dict(f, verb=verb)
            subject = f["actor"]
            action = (
                "did not " + verb
                if f["negative"]
                else verb + "d"
                if verb == "donate"
                else "rented"
            )
            text = f"At the warehouse {subject} {action} {f['count']} {f['item']} to {f['recipient']}."
            yield {"id": f"x-open-{i}", "type": "open", "text": text, "facts": [f]}
    yield from load(PROSE)


def inventory(folder):
    rows = list(generate())
    texts = {r["text"] for r in rows}
    counts = Counter(r["type"] for r in rows)
    if (
        counts != SIZES
        or len(texts) != len(rows)
        or len({r["id"] for r in rows}) != len(rows)
    ):
        raise ValueError("replica inventory drift")
    old, known = primary.history()
    seen = known | {signature(f) for r in primary.rows() for f in r["facts"]}
    report = screen(texts)
    report["overlap"]["recent"] = len(
        texts & (old | {r["text"] for r in primary.rows()})
    )
    if any(report["overlap"].values()):
        raise ValueError(report["overlap"])
    keys = sorted(texts, key=digest)
    batches(folder, "source", keys)
    save(folder / "panel.json", rows)
    report.update(
        counts=counts,
        prose=sha(PROSE),
        panel=sha(folder / "panel.json"),
        inputs=digest("\n".join(keys)),
        repeated_reports=Counter(
            r["type"] for r in rows if any(signature(f) in seen for f in r["facts"])
        ),
    )
    save(folder / "inventory.json", report)
