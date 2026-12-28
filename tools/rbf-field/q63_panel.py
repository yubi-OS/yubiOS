"""Counterbalanced predicate, position and scope challenges. No prediction access."""

import itertools
import random

from q53_data import load, save, sha
from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST
from q55_freeze import digest
from q55b_generate import PART
from q60_crop import screen
from q62_panel import pair
from q62_reference import ROOT as PRIOR
from q62_reference import references

ROOT = PRIOR.parent / "q63"
PANELS = ("focus", "interruption")
SEED = 630342
VIEWS = (
    ("alone", "clean"),
    ("first", "yes"),
    ("first", "no"),
    ("last", "yes"),
    ("last", "no"),
)


def clause(f, panel, form):
    a, b, v, n, t, neg = (
        f[k] for k in ("actor", "recipient", "verb", "count", "item", "negative")
    )
    obj = f"{n} {t}"
    active = "did not " + v if neg else PAST[v]
    passive = ("not " if neg else "") + PART[v]
    if panel == "focus":
        return (
            f"it was {a} who {active} {obj} to {b}",
            f"to {b}, {a} {active} {obj}",
            f"the audit found that {obj} were {passive} by {a} to {b}",
            f"the file establishes that {a} {active} {b} {obj}",
        )[form]
    return (
        f"{a}, as the archivist confirmed, {active} {obj} to {b}",
        f"{a} {active}, according to the log, {obj} to {b}",
        f"{obj} were, as the clerk verified, {passive} to {b} by {a}",
        f"{b}, the record makes clear, was {passive} {obj} by {a}",
    )[form]


def generate():
    rng = random.Random(SEED)
    for block in range(16):
        people = pair(2, block)
        verbs = rng.sample(tuple(PAST), 4)
        objects = rng.sample(ITEMS, 2)
        counts = rng.sample(NUMBERS, 2)
        for form, neg, flip in itertools.product(
            range(4), (False, True), (False, True)
        ):
            i = form % 2
            v, w = verbs[2 * i : 2 * i + 2]
            a, b = people[::-1] if flip else people
            f = {
                "actor": a,
                "recipient": b,
                "verb": v,
                "count": counts[i],
                "item": objects[i],
                "negative": neg,
            }
            for panel in PANELS:
                base = clause(f, panel, form)
                for position, noise in VIEWS:
                    phrase = (
                        ("not " if noise == "no" else "")
                        + "to "
                        + w
                        + " the "
                        + objects[i]
                    )
                    aside = (
                        "regardless of the recommendation "
                        if i
                        else "despite an earlier intention "
                    ) + phrase
                    text = {
                        "alone": base,
                        "first": aside + ", " + base,
                        "last": base + ", " + aside,
                    }[position]
                    yield {
                        "panel": panel,
                        "block": block,
                        "form": form,
                        "noise": noise,
                        "position": position,
                        "text": text[0].upper() + text[1:] + ".",
                        "gold": f,
                        "proposal": None if noise == "clean" else w,
                    }


def prepare(folder):
    rows = list(generate())
    texts = sorted({r["text"] for r in rows}, key=digest)
    history = screen(texts)
    old = references()
    for path in (
        "q60/validation",
        "q61",
        "q61/modifier",
        "q62",
        "q62/placement",
        "q62/modifier",
    ):
        panel = load(ROOT.parent / path / "panel.json")
        history["overlap"][path] = len(
            set(texts).intersection(r["text"] for r in panel)
        )
        if path.startswith("q62"):
            old += panel
    dyads = lambda records: {
        tuple(sorted((r["gold"]["actor"], r["gold"]["recipient"]))) for r in records
    }
    if (
        len(texts) != len(rows)
        or len(rows) != 2560
        or dyads(old) & dyads(rows)
        or len(dyads(rows)) != 16
        or any(history["overlap"].values())
        or set(texts).intersection(r["text"] for r in old)
    ):
        raise ValueError("test contamination")
    save(folder / "panel.json", rows)
    batches(folder, "source", texts)
    audit = {
        "history": history,
        "rows": len(rows),
        "blocks": 16,
        "seed": SEED,
        "q62_vector_dyads_shared": 0,
        "keys": digest("\n".join(texts)),
        "panel": sha(folder / "panel.json"),
    }
    save(folder / "audit.json", audit)
    return audit
