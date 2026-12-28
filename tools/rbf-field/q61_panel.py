"""Q61 held-out reports. Gold clock-free event spans are for evaluation and oracle only."""

import itertools
import random
import re

from q53_data import HERE, load
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55b_generate import parse, phrase
from q60_crop import screen

ROOT = HERE.parents[1] / "papers/data/rbf-field/q61"
SEED = 610342
STYLES = ("active", "passive", "dative", "recipient")


def inset(event):
    """Use an unseen internal adverb while preserving each scoped assertion."""
    clause, f = event
    words = clause.split()
    words.insert(
        words.index("not") + 1
        if "not" in words
        else next((i + 1 for i, w in enumerate(words) if w in ("was", "were")), 1),
        "actually",
    )
    return " ".join(words), f


def generate():
    rows = []
    rng = random.Random(SEED)
    for i in range(16):
        _block(rows, i, rng)
    return rows


def _block(rows, i, rng):
    # Distinct cross-half reference pairs for each block. Reuse people.
    a, b = PEOPLE[i % 8], PEOPLE[8 + (i % 8 + 3 * (i // 8)) % 8]
    c, d = b, a
    if i % 4 in (2, 3):
        d = PEOPLE[(i + 1) % 8]
    if i % 4 == 3:
        c = PEOPLE[8 + (i + 5) % 8]
    verbs, counts, items = (rng.sample(list(x), 2) for x in (PAST, NUMBERS, ITEMS))

    def clause(k, neg):
        actor, recipient = ((a, b), (c, d))[k]
        f = {
            "actor": actor,
            "recipient": recipient,
            "verb": verbs[k],
            "count": counts[k],
            "item": items[k],
            "negative": neg,
        }
        return phrase(f, STYLES[(i + k * (1 + i // 4)) % 4])[:-1], f

    def add(family, *parts):
        text, spans, gold = "", [], []
        for p in parts:
            if isinstance(p, str):
                text += p
            else:
                core, f = p
                spans.append([len(text), len(text) + len(core)])
                gold.append(f)
                text += core
        rows.append(
            {
                "id": f"r{len(rows):04}",
                "block": i,
                "family": family,
                "text": text + ".",
                "spans": spans,
                "gold": gold,
            }
        )

    for sign, other in itertools.product((False, True), repeat=2):
        x, y = clause(0, sign), clause(1, other)
        for left, right in ((x, y), (y, x)):
            add("dual_link", left, ", while ", right)
            add("dual_plain", left, " but ", right)
            add(
                "dual_attribution",
                "A witness confirmed that ",
                left,
                "; an auditor also confirmed that ",
                right,
            )
            add(
                "dual_inset",
                "The minutes report that ",
                inset(left),
                ", while ",
                inset(right),
            )
        add("condition", "If ", y[0], ", the balance would change. In fact, ", x)
        add("rumor", x, ". The rumor that ", y[0], " remains unverified")
    for sign in (False, True):
        x = clause(0, sign)
        add("solo", "The official transcript confirms that ", x)
        add("empty", "The possibility that ", x[0], " was never confirmed")


def naive(text):
    """Split on ordinary clause separators. Keep attribution and scope cues."""
    sep = re.search(r", while | but |; |\. ", text)
    end = len(text.rstrip("."))
    return [[0, sep.start()], [sep.end(), end]] if sep else [[0, end]]


def syntax(text):
    """Give the source grammar every recognizable transfer, ignoring assertion."""
    tokens = list(re.finditer(r"\w+|[^\w\s]", text))
    spans = []
    for i, t in enumerate(tokens):
        if spans and t.start() < spans[-1][1]:
            continue
        for end in reversed(tokens[i + 4 : i + 14]):
            if parse(text[t.start() : end.end()] + "."):
                spans.append([t.start(), end.end()])
                break
        if len(spans) == 2:
            break
    return spans


def audit(rows):
    keys = {r["text"] for r in rows}
    checks = screen(keys)
    previous = ROOT.parent / "q60/validation"
    seen = {r["text"] for r in load(previous / "panel.json")}
    seen.update(s for v in load(previous / "menu.json").values() for s in v)
    if (
        len(rows) != len(keys)
        or len(rows) != 704
        or keys & seen
        or any(checks["overlap"].values())
    ):
        raise ValueError("report collision or unexpected size")
    for r in rows:
        if [
            parse(r["text"][a:b].replace(" actually ", " ") + ".")
            for a, b in r["spans"]
        ] != r["gold"]:
            raise ValueError("unreadable fixture")
    return {
        "rows": len(rows),
        "screen": checks,
        "validation_overlap": len(seen & keys),
        "seed": SEED,
    }
