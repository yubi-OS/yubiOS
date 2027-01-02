"""Q61 follow-up. Refit completeness with reference-only internal adverbs."""

import itertools
import random
from collections import Counter

import q61_boundary as detector
import q61_panel as panel
from q53_data import load, save, sha
from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55_freeze import digest
from q55b_generate import parse, phrase
from q61_sources import carrier

ROOT = panel.ROOT / "modifier"
TRAIN = ("quietly", "personally", "promptly", "finally")
TEST = ("recently", "eventually", "previously", "subsequently")
SEED = 611342


def _insert(text, spans, word):
    """Update offsets from original labels without pattern-matching test subjects."""
    new = {}
    shift = 0
    for a, b in sorted(spans):
        start, end = a + shift, b + shift
        before = next(
            m.start()
            for m in detector.TOKEN.finditer(text, start, end)
            if detector.TAG.get(m.group().lower()) == "verb"
        )
        text = text[:before] + word + " " + text[before:]
        shift += len(word) + 1
        new[start, end + len(word) + 1] = spans[a, b]
    return text, new


def fit():
    base = detector.fit()
    examples, labels = [], []
    for i, (text, gold) in enumerate(detector._samples()):
        for t, g in ((text, gold), _insert(text, gold, TRAIN[i % len(TRAIN)])):
            found = 0
            for ix, x, _ in detector._windows(t):
                examples.append(x)
                labels.append(1 if ix in g else -1)
                found += ix in g
            if found != len(g):
                raise ValueError("reference offset drift")
    return {
        **base,
        "boundary": detector._logistic(examples, labels),
        "windows": len(examples),
        "complete": labels.count(1),
        "augmented_reports": 1024,
    }


def generate():
    rng = random.Random(SEED)
    rows = []
    for i in range(16):
        a, b = PEOPLE[i % 8], PEOPLE[8 + (i % 8 + 2 + 4 * (i // 8)) % 8]
        verbs, counts, items = (
            rng.sample(list(values), 2) for values in (PAST, NUMBERS, ITEMS)
        )
        for signs in itertools.product((False, True), repeat=2):
            events = []
            for j, (actor, recipient) in enumerate(((a, b), (b, a))):
                f = {
                    "actor": actor,
                    "recipient": recipient,
                    "verb": verbs[j],
                    "negative": signs[j],
                    "item": items[j],
                    "count": counts[j],
                }
                core = phrase(f, panel.STYLES[(i + j) % 4])[:-1]
                if parse(core + ".") != f:
                    raise ValueError("fixture drift")
                modified, _ = _insert(
                    core, {(0, len(core)): True}, TEST[(i + 2 * j) % 4]
                )
                events.append((modified, f))
            for (x, m), (y, n) in (events, events[::-1]):
                intro, join = (
                    ("Records indicate that ", ", while ")
                    if i % 2
                    else ("The team confirmed that ", "; a witness confirmed that ")
                )
                k = len(intro)
                l = k + len(x) + len(join)
                rows.append(
                    {
                        "id": f"a{len(rows):03}",
                        "block": i,
                        "family": "dual_single_intro" if i % 2 else "dual_two_intros",
                        "gold": [m, n],
                        "spans": [[k, k + len(x)], [l, l + len(y)]],
                        "text": intro + x + join + y + ".",
                    }
                )
    return rows


def prepare(dest):
    base = detector.fit()
    updated = fit()
    rows = generate()
    texts = {r["text"] for r in rows}
    if len(texts) != 128 or texts & {r["text"] for r in panel.generate()}:
        raise ValueError("repeated report")
    cuts = {}
    inputs = set()
    for r in rows:
        t = r["text"]
        methods = {
            "learned": detector.spans(updated, t),
            "naive": panel.naive(t),
            "original": detector.spans(base, t),
            "oracle": r["spans"],
        }
        cuts[r["id"]] = methods
        for spans in methods.values():
            inputs.update(carrier(t, *span) for span in spans)
    save(dest / "panel.json", rows)
    save(dest / "cuts.json", cuts)
    keys = sorted(inputs, key=digest)
    batches(dest, "variant", keys)
    receipt = {
        "seed": SEED,
        "reports": len(rows),
        "fit": detector.receipt(updated),
        "train": TRAIN,
        "test": TEST,
        "panel": sha(dest / "panel.json"),
        "cuts": sha(dest / "cuts.json"),
        "inputs": len(keys),
        "keys": digest("\n".join(keys)),
    }
    save(dest / "audit.json", receipt)
    return receipt


def diagnostics():
    """How many original boundaries change? No new vectors are used here."""
    updated = fit()
    rows = load(panel.ROOT / "panel.json")
    out = {}
    for row in rows:
        spans = [list(p) for p in detector.spans(updated, row["text"])]
        counts = out.setdefault(row["family"], Counter())
        counts["reports"] += 1
        counts["exact"] += spans == row["spans"]
        counts["extra"] += sum(s not in row["spans"] for s in spans)
    return out
