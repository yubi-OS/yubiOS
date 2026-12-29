"""Q65 prospective tests, paired reversals and independent source restrictions."""

from collections import Counter
from functools import lru_cache
from itertools import combinations, product
from random import Random

import q64_panel
import q64b_bind
import q64b_panel
from q53_data import HERE, load, save, sha
from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE, fact, reference
from q55_freeze import digest
from q55b_generate import PART, phrase
from q60_crop import screen
from q61_sources import carrier
from q62_reference import references
from q64b_panel import accepted

ROOT = q64b_panel.ROOT.parent / "q65"
PROSE = HERE / "q65_prose.json"
FAMILIES = ("request", "agenda")
TYPES = ("single", "dual", "empty", "open")


def signature(frame):
    return tuple(sorted(frame.items()))


@lru_cache(maxsize=1)
def history():
    old = references() + list(q64_panel.generate()) + q64b_panel.rows()
    for name in (
        "q60/validation",
        "q61",
        "q61/modifier",
        "q62",
        "q62/placement",
        "q62/modifier",
        "q63",
    ):
        old += load(ROOT.parent / name / "panel.json")
    texts = {r["text"] for r in old}
    texts.update(load(ROOT.parent / "q63/order.json").values())
    texts.update(t.replace(" never ", " almost ") for t in list(texts))
    facts = {signature(fact(s)) for s in reference()}
    for r in old:
        for f in r.get("facts", []) + (
            [r["gold"]] if isinstance(r.get("gold"), dict) else []
        ):
            facts.add(signature(f))
    return texts, facts


def fixture():
    rng = Random(6500342)
    pairs = rng.sample(list(combinations(PEOPLE, 2)), 32)
    _, past = history()
    used = set(past)
    for i, (a, b) in enumerate(pairs):
        panel, block = divmod(i, 16)
        kind = FAMILIES[panel]
        verbs = rng.sample(list(PAST), 6)
        slots = []
        for j in range(4):
            v = verbs[j]

            def frame(n, t, flip, neg, a=a, b=b, v=v):
                return {
                    "actor": b if flip else a,
                    "recipient": a if flip else b,
                    "verb": v,
                    "count": n,
                    "item": t,
                    "negative": neg,
                }

            pool = list(product(NUMBERS, ITEMS))
            rng.shuffle(pool)
            for n, t in pool:
                quartet = [
                    frame(n, t, f, s) for f, s in product((False, True), repeat=2)
                ]
                if all(signature(x) not in used for x in quartet) and all(
                    x["item"] != t and x["count"] != n for x in slots
                ):
                    break
            else:
                raise ValueError("no unused payload")
            slots.append(quartet[0])
            used.update(map(signature, quartet))
            for f in quartet:
                actor, recipient = f["actor"], f["recipient"]
                neg = f["negative"]
                active = "did not " + v if neg else PAST[v]
                passive = ("not " if neg else "") + PART[v]
                sentence = (
                    (
                        f"The desk journal records that {actor} {active} {n} {t} to {recipient}.",
                        f"In the same week {recipient} was {passive} {n} {t} by {actor}.",
                        f"The clerk has confirmed that {actor} {active} {recipient} {n} {t}.",
                        f"In the north wing, {n} {t} were {passive} by {actor} to {recipient}.",
                    ),
                    (
                        f"As the clerk explained, {n} {t} were {passive} to {recipient} by {actor}.",
                        f"On the final afternoon {actor}, the treasurer, {active} {n} {t} to {recipient}.",
                        f"To {recipient}, {actor} {active} {n} {t} during the exchange.",
                        f"The account makes clear that {recipient} was {passive} {n} {t} by {actor}.",
                    ),
                )[panel][j]
                before = (j + block) % 2 == 0
                other = verbs[(j + 3) % 6]
                for view in ("clean", "neutral", "cue"):
                    signal = (("never", "almost"), ("not", "widely"))[panel][
                        int(view != "cue")
                    ]
                    extra = (
                        f"The written request to {other} more {t} {signal} reached the board."
                        if panel == 0
                        else f"A motion to {other} the remaining {t} was {signal} discussed."
                    )
                    text = (
                        sentence
                        if view == "clean"
                        else " ".join(
                            [extra, sentence] if before else [sentence, extra]
                        )
                    )
                    flip = actor != a
                    yield {
                        "id": f"{kind}-{block}-{j}-{int(neg)}-{int(flip)}-{view}",
                        "type": kind,
                        "block": block,
                        "form": j,
                        "flip": flip,
                        "before": before,
                        "view": view,
                        "text": text,
                        "facts": [f],
                    }
        for j, slot in enumerate(slots):
            f = dict(slot, negative=bool((j + i) % 2))
            if j % 2:
                f.update(actor=b, recipient=a)
            g = dict(
                slots[(j + 1) % 4],
                actor=f["recipient"],
                recipient=f["actor"],
                negative=not f["negative"],
            )
            clause = phrase(f)[:-1]
            guard = (
                f"There is a possibility that {clause}.",
                f"Did the file confirm that {clause}?",
                f"Suppose {clause}.",
                f"The allegation that {clause} remains unverified.",
            )[j]
            yield {
                "id": f"guard-{i}-{j}",
                "type": "guard",
                "form": j,
                "text": guard,
                "facts": [],
            }
            style = ("active", "recipient", "dative", "passive")
            text = (
                phrase(f, style[j])[:-1]
                + ("; then ", ". Separately, ", " but ", ". ")[j]
                + phrase(g, style[(j + 1) % 4])
            )
            yield {
                "id": f"two-{i}-{j}",
                "type": "two",
                "form": j,
                "text": text,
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
            "request": 768,
            "agenda": 768,
            "guard": 128,
            "two": 128,
            "single": 64,
            "dual": 24,
            "empty": 32,
            "open": 8,
        }
    ):
        raise ValueError((counts, len(texts)))
    old, seen = history()
    report = screen(texts)
    report["overlap"]["recent"] = len(old & texts)
    if any(report["overlap"].values()):
        raise ValueError(report["overlap"])
    repeats = Counter(
        r["type"] for r in data if any(signature(f) in seen for f in r["facts"])
    )
    keys = sorted(texts, key=digest)
    batches(folder, "source", keys)
    save(folder / "panel.json", data)
    report.update(
        counts=counts,
        prose=sha(PROSE),
        panel=sha(folder / "panel.json"),
        inputs=digest("\n".join(keys)),
        repeated_reports=repeats,
    )
    save(folder / "inventory.json", report)
    return report


def prepare(folder, *, guarded=False):
    if guarded:
        import q65_caution as reader
        from q65_replica import generate as reports
    else:
        import q65_source as reader

        reports = rows

    base, prior, model = q64_panel.models(), q64b_bind.fit(), reader.fit()
    texts = {r["text"] for r in reports()}
    if texts.intersection(reader.train_texts()):
        raise ValueError("source training overlap")
    spans = set()
    cuts = {}
    for t in sorted(texts, key=digest):
        old = q64_panel.spans(t, base)["accepted"]
        prev = q64b_bind.infer(prior, t)
        current = reader.infer(model, t)
        cuts[digest(t)] = {"old": old, "prior": prev, "trace": current}
        for a, b in old + [m["span"] for m in accepted(prev) + accepted(current)]:
            if not 0 <= a < b <= len(t):
                raise ValueError("offset out of bounds")
            spans.add(carrier(t, a, b))
    span_inputs = sorted(spans - texts, key=digest)
    batches(folder, "span", span_inputs)
    save(folder / "cuts.json", cuts)
    save(
        folder / "design.json",
        {
            "cuts": sha(folder / "cuts.json"),
            "spans": len(span_inputs),
            "span_inputs": digest("\n".join(span_inputs)),
            "reader": reader.receipt(model),
        },
    )
