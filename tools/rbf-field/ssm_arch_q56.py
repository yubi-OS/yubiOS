"""Restricted two-way sender comparison in the frozen Q56 vocabulary.

Each trial supplies two opposite Q55b options and fixes everything except the
sender. One query vector goes to each reader. This is a ranking test only.
The Q55/56 panels have already used all cross-group name pairs, so the unit
of novelty here is the unordered pair together with its predicate.
"""

from pathlib import Path

import numpy as np
from q53_data import sha
from q55_frames import PAST
from q55b_generate import PART, phrase
from q56_select import Selector

DIRECTION = "ad408165aacc84c9c9230e3ed0e41105e91b577fd5436e6bec9a7002927049a0"
CELLS = (
    "active_actor_first",
    "active_recipient_first",
    "passive_actor_first",
    "passive_recipient_first",
)
CASES = (
    ("Aria", "Kai", "lend", 6, "maps"),
    ("Aria", "Esme", "mail", 9, "tickets"),
    ("Hugo", "Cleo", "give", 3, "cards"),
    ("Hugo", "David", "sell", 7, "books"),
    ("Iris", "Luca", "give", 4, "keys"),
    ("Iris", "Priya", "show", 11, "photos"),
    ("Milo", "Esme", "lend", 5, "posters"),
    ("Milo", "Zane", "send", 10, "letters"),
    ("Nora", "David", "mail", 8, "stamps"),
    ("Nora", "June", "sell", 2, "coins"),
    ("Omar", "Priya", "give", 9, "posters"),
    ("Omar", "Kai", "show", 4, "maps"),
    ("Ravi", "Zane", "mail", 7, "photos"),
    ("Ravi", "Cleo", "send", 5, "keys"),
    ("Tess", "June", "show", 3, "coins"),
    ("Tess", "Luca", "lend", 8, "books"),
)


def _queries(a, b, verb, n, item):
    past, part, obj = PAST[verb], PART[verb], f"{n} {item}"
    return [
        f"Just before the bell rang, {a} {past} {obj} to {b}.",
        f"To {b}, {a} {past} {obj} just before the bell rang.",
        f"Just before the bell rang, {obj} were {part} by {a} to {b}.",
        f"Just before the bell rang, {obj} were {part} to {b} by {a}.",
        f"It was {a} who {past} {obj} to {b} during the reunion.",
        f"It was to {b} that {a} {past} {obj} during the reunion.",
        f"It was by {a} that {obj} were {part} to {b} during the reunion.",
        f"It was to {b} that {obj} were {part} by {a} during the reunion.",
    ]


def trials():
    for left, right, verb, n, item in CASES:
        options, queries = [], []
        for a, b in ((left, right), (right, left)):
            frame = {
                "actor": a,
                "recipient": b,
                "verb": verb,
                "count": n,
                "item": item,
                "negative": False,
            }
            options.append({"text": phrase(frame, "passive"), "frame": frame})
            queries.append(_queries(a, b, verb, n, item))
        yield {"route": "event", "options": options}, list(zip(*queries, strict=True))


def texts():
    """Stable collection order. Candidates and fresh queries are all unique."""
    strings = []
    for proposal, paired in trials():
        strings.extend(o["text"] for o in proposal["options"])
        for pair in paired:
            strings.extend(pair)
    if len(strings) != len(set(strings)):
        raise ValueError("repeated text")
    return sorted(strings)


def _metrics(pred):
    correct = pred == np.array([0, 1])
    return {
        "pairs": len(pred),
        "both_correct": int(correct.all(axis=1).sum()),
        "same_sender": int((pred[:, 0] == pred[:, 1]).sum()),
        "both_reversed": int((~correct).all(axis=1).sum()),
        "individual_correct": int(correct.sum()),
    }


def _summarize(pairs):
    x = np.asarray(pairs)
    pred, nearest = x[:, :, 0], x[:, :, 1]
    base = (pred == [0, 1]).all(axis=1)
    test = (nearest == [0, 1]).all(axis=1)
    return {
        "q56": _metrics(pred),
        "chord": _metrics(nearest),
        "near_matches": int(x[:, :, 2].sum()),
        "chord_gained": int((test & ~base).sum()),
        "chord_lost": int((base & ~test).sum()),
        "changed": int((pred != nearest).sum()),
    }


def _compare(bank, selector):
    """Expose only the query vector, fixed proposal and its two vectors."""
    cells = {name: [] for name in CELLS}
    all_pairs = []
    for proposal, paired in trials():
        vectors = np.stack([bank[o["text"]] for o in proposal["options"]])
        for k, strings in enumerate(paired):
            results = []
            for text in strings:
                result = selector.select(bank[text], proposal, vectors)
                # Q56 already computes the nearest unit reference on precisely
                # these candidates before adding its learned signed role scores.
                results.append(
                    (
                        result["index"],
                        result["cosine_index"],
                        result["reason"] == "near-match",
                    )
                )
            cells[CELLS[k % 4]].append(results)
            all_pairs.append(results)
    return {
        "overall": _summarize(all_pairs),
        "grammar": {name: _summarize(pairs) for name, pairs in cells.items()},
    }


def run(bank, weights):
    """Evaluate the original selector checkpoint, without fitting parameters."""
    if sha(Path(weights) / "direction.npz") != DIRECTION:
        raise ValueError("different Q56 direction checkpoint")
    return {"direction_sha256": DIRECTION, **_compare(bank, Selector(weights))}
