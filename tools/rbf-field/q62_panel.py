"""Prospective Q62 vector and source panels. No model prediction joins."""

import itertools
import random

from q53_data import HERE, load, save, sha
from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55_freeze import digest
from q60_crop import screen
from q61_sources import carrier
from q62_reference import ROOT, STYLES, core, references

SEED = 620342
MODIFIERS = (
    "formally",
    "duly",
    "directly",
    "subsequently",
    "privately",
    "recently",
    "eventually",
    "officially",
)


def pair(group, i):
    return PEOPLE[i % 8], PEOPLE[8 + (i % 8 + 2 * group + i // 8) % 8]


def vector_rows():
    rng = random.Random(SEED)
    for group, panel in enumerate(("prefix", "suffix")):
        for i in range(16):
            a, b = pair(group, i)
            verbs = rng.sample(tuple(PAST), 4)
            nums, items = rng.sample(NUMBERS, 2), rng.sample(ITEMS, 2)
            for j, style, neg, flip in itertools.product(
                range(2), STYLES, (False, True), (False, True)
            ):
                actor, recipient = (b, a) if flip else (a, b)
                v, w = verbs[2 * j : 2 * j + 2]
                f = {
                    "actor": actor,
                    "recipient": recipient,
                    "verb": v,
                    "count": nums[j],
                    "item": items[j],
                    "negative": neg,
                }
                word = MODIFIERS[(i + STYLES.index(style) + 2 * j) % 4 + group * 4]
                clause = core(f, style, word)
                for noise in ("clean", "yes", "no"):
                    proposed = f"{'not ' if noise == 'no' else ''}to {w} the {items[j]}"
                    if panel == "prefix":
                        lead = (
                            ""
                            if noise == "clean"
                            else f"Although there was a plan {proposed}, "
                        )
                        body = (
                            f"{'the' if lead else 'The'} clerk verified that {clause}."
                        )
                        text = lead + body
                    else:
                        extra = (
                            ""
                            if noise == "clean"
                            else f", irrespective of an earlier suggestion {proposed}"
                        )
                        text = f"The final record confirms that {clause}{extra}."
                    yield {
                        "text": text,
                        "gold": f,
                        "panel": panel,
                        "block": i,
                        "style": style,
                        "noise": noise,
                        "proposal": w if noise != "clean" else None,
                    }


def reports():
    """Re-use each core with varying stance. Only reference evidence changes across identity triplets."""
    rng = random.Random(SEED + 1)
    cues = {
        "asserted": ("The audit confirms that _.", "The finding that _ was verified."),
        "planned": (
            "The tentative plan calls for the following outcome: _.",
            "The proposed ledger entry reads “_”. No transfer is being asserted.",
        ),
        "hypothetical": (
            "For this exercise, suppose _.",
            "If _, the totals would differ.",
        ),
        "reported": (
            "An unverified rumor alleges that _.",
            "The assertion that _ has never been confirmed.",
        ),
        "questioned": ("Can you establish whether _?", "Is there proof that _?"),
    }
    links = {
        "same": "Both descriptions concern the same transfer.",
        "distinct": "They concern separate transfers.",
        "unknown": "The entries give no event reference.",
    }
    for i in range(16):
        yield from _source_block(i, rng, cues, links)


def _source_block(i, rng, cues, links):
    a, b = pair(2, i)
    v, w = rng.sample(tuple(PAST), 2)
    count, num = rng.sample(NUMBERS, 2)
    item, obj = rng.sample(ITEMS, 2)

    def make(neg, second=False, other=False):
        f = {
            "actor": b if other else a,
            "recipient": a if other else b,
            "verb": w if other else v,
            "count": num if other else count,
            "item": obj if other else item,
            "negative": neg,
        }
        return core(
            f,
            STYLES[(i + second) % 4],
            ("openly", "discreetly", "willingly", "privately")[i % 4]
            if not second
            else "",
        ), f

    def build(kinds, events, identity="none", variant=0):
        text = ""
        mentions = []
        for j, (kind, (clause, f)) in enumerate(zip(kinds, events, strict=True)):
            left, right = cues[kind][(variant + j) % 2].split("_")
            text += (" " if j else "") + left
            start = len(text)
            text += clause + right
            mentions.append(
                {"span": [start, start + len(clause)], "scope": kind, "gold": f}
            )
        if identity != "none":
            text += " " + links[identity]
        return {"text": text, "mentions": mentions, "identity": identity, "block": i}

    for neg in (False, True):
        x = make(neg)
        for kind in cues:
            yield build([kind], [x], variant=i % 2)
        for j, kind in enumerate(cues):
            other = make(not neg, True, True)
            for rev in (False, True):
                bundle = [("asserted", x), (kind, other)]
                if rev:
                    bundle.reverse()
                kinds, events = zip(*bundle)
                yield build(kinds, events, "distinct", (i + j) % 2)
        for other_neg in (False, True):
            for link in links:
                yield build(
                    ("asserted", "asserted"),
                    [x, make(other_neg, True)],
                    link,
                    (i + 1) % 2,
                )


# Labels describe mentions. Opposite signs of one transfer flag a conflict.


def design(folder):
    import q61_boundary
    import q61_modifier
    import q62_context

    rows = list(vector_rows())
    source = list(reports())
    if (
        len(rows) != 3072
        or len(source) != 672
        or len({r["text"] for r in rows + source}) != 3744
    ):
        raise ValueError("panel coverage or duplication")
    baseline = q61_boundary.fit()
    modifier = q61_modifier.fit()
    joint = q62_context.fit()
    texts = {r["text"] for r in rows}
    cuts = {}
    for r in source:
        t = r["text"]
        out = q62_context.infer(joint, t)
        arms = cuts[digest(t)] = {
            "q61": [list(s) for s in q61_boundary.spans(baseline, t)],
            "aug": [list(s) for s in q61_boundary.spans(modifier, t)],
            "joint": out,
        }
        for s in arms["q61"] + arms["aug"] + [a["span"] for a in out["mentions"]]:
            texts.add(carrier(t, *s))
    for name, data in (("panel", rows), ("reports", source), ("cuts", cuts)):
        save(folder / (name + ".json"), data)
    train = {r["text"] for r in references()}
    checked = texts | {r["text"] for r in source}
    audit = screen(checked)
    for prev in ("q60/validation", "q61", "q61/modifier"):
        past = {r["text"] for r in load(ROOT.parent / prev / "panel.json")}
        audit["overlap"][prev] = len(past & checked)
    audit["overlap"]["reference"] = len(checked & train)
    if any(audit["overlap"].values()):
        raise ValueError(audit["overlap"])
    ordered = sorted(texts, key=digest)
    batches(folder, "source", ordered)
    receipt = {
        "seed": SEED,
        "inputs": len(ordered),
        "keys": digest("\n".join(ordered)),
        "screen": audit,
        "context": q62_context.receipt(joint),
        "files": {k: sha(folder / (k + ".json")) for k in ("panel", "reports", "cuts")},
        "scripts": {
            k: sha(HERE / ("q62_" + k + ".py"))
            for k in ("reference", "panel", "selector", "context", "recount")
        },
        "challenge": sha(HERE / "q62_challenge.json"),
    }
    save(folder / "audit.json", receipt)
    return receipt
