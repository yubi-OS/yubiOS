"""Recount Q62 competing proposals from public captions and picks alone.

No model, vector, fitting code or primary scoring function enters this check.
Each block contributes all 64 competing views, including absent event routes.
"""

from collections import Counter
from functools import lru_cache
from hashlib import sha256
from itertools import product
from operator import itemgetter

import numpy as np
from q55_frames import FIELDS, VALUES
from q55b_generate import parse

PANELS = ("prefix", "suffix")
VIEWS = ("clean", "yes", "no")
READERS = ("q62", "q56", "matched")
BLOCKS = 16
roles = itemgetter("actor", "recipient")
fields = itemgetter(*FIELDS)
frame = lru_cache(maxsize=32768)(parse)


def _targets(row):
    if not isinstance(row, dict):
        raise TypeError("invalid report")
    panel, view, block = (row.get(k) for k in ("panel", "noise", "block"))
    text, gold = row.get("text"), row.get("gold")
    if (
        panel not in PANELS
        or view not in VIEWS
        or type(block) is not int
        or not 0 <= block < BLOCKS
        or not isinstance(text, str)
        or not text.strip()
        or not isinstance(gold, dict)
        or gold.keys() != set(FIELDS)
        or type(gold["count"]) is not int
        or type(gold["negative"]) is not bool
        or any(gold[f] not in vals for f, vals in zip(FIELDS, VALUES))
        or gold["actor"] == gold["recipient"]
    ):
        raise ValueError("invalid report, block or target")
    return panel, view, block, sha256(text.encode()).hexdigest(), gold


def _predictions(menu, picks):
    if (
        not isinstance(menu, list)
        or len(menu) not in (0, 13)
        or not all(isinstance(s, str) for s in menu)
        or len(set(menu)) != len(menu)
        or not isinstance(picks, dict)
        or not all(f"{name}_13" in picks for name in READERS)
    ):
        raise ValueError("invalid menu or missing arm")
    indices = [picks[f"{name}_13"] for name in READERS]
    if not menu:
        if any(j is not None for j in indices):
            raise ValueError("index on empty menu")
        return [None] * len(indices)
    if any(type(j) is not int or not 0 <= j < 13 for j in indices):
        raise ValueError("invalid index")
    options = [frame(s) for s in menu]
    if None in options:
        raise ValueError("unparseable caption")
    # Check the full direction x verb x polarity set, independent of ordering.
    first = options[0]
    verbs = {f["verb"] for f in options}
    directions = [roles(first), roles(first)[::-1]]
    if (
        len(verbs) != 2
        or any(
            (f["count"], f["item"]) != (first["count"], first["item"]) for f in options
        )
        or {(roles(f), f["verb"], f["negative"]) for f in options}
        != set(product(directions, verbs, (True, False)))
    ):
        raise ValueError("incomplete event combinations")
    return [options[j] for j in indices]


def _tail(differences):
    """Coefficients of the product of x**d + x**(-d), retaining zero ties."""
    ways = Counter({0: 1})
    for d in differences:
        updated = Counter()
        for total, count in ways.items():
            updated[total + d] += count
            updated[total - d] += count
        ways = updated
    threshold = abs(sum(differences))
    extreme = sum(n for total, n in ways.items() if abs(total) >= threshold)
    return extreme / (1 << len(differences))


def _contrast(hits, baseline, draws):
    # One row per observation. The columns are block, Q62, Q56, matched.
    a = np.asarray(hits, dtype=int)
    wins = a[:, 1] - a[:, baseline]
    diffs = np.zeros(BLOCKS, dtype=int)
    np.add.at(diffs, a[:, 0], wins)
    boot = 100 * diffs[draws].sum(axis=1) / len(hits)
    return {
        "q62": int(a[:, 1].sum()),
        "baseline": int(a[:, baseline].sum()),
        "n": len(hits),
        "wins": int((wins > 0).sum()),
        "losses": int((wins < 0).sum()),
        "p": _tail(diffs.tolist()),
        "delta_pp": 100 * int(wins.sum()) / len(hits),
        "ci_pp": np.percentile(boot, [2.5, 97.5]).tolist(),
    }


def recount(rows, menus, choices):
    """Compare Q62 with each baseline on the same two competing views."""
    seen = set()
    targets = {
        (p, b): {k: Counter() for k in VIEWS} for p, b in product(PANELS, range(BLOCKS))
    }
    hits = {p: {"fact": [], "direction": []} for p in PANELS}
    for row in rows:
        panel, view, block, key, gold = _targets(row)
        if key in seen or key not in menus or key not in choices:
            raise ValueError("duplicate report or missing coverage")
        seen.add(key)
        targets[panel, block][view][fields(gold)] += 1
        selected = _predictions(menus[key], choices[key])
        if view != "clean":
            hits[panel]["fact"].append([block, *(f == gold for f in selected)])
            hits[panel]["direction"].append(
                [block, *(f is not None and roles(f) == roles(gold) for f in selected)]
            )
    for group in targets.values():
        if (
            group["clean"].total() != 32
            or not group["clean"] == group["yes"] == group["no"]
        ):
            raise ValueError("incomplete or unmatched views")
    draws = np.random.default_rng(620342).integers(0, BLOCKS, size=(20000, BLOCKS))
    return {
        p: {
            name: {
                metric: _contrast(values, column, draws)
                for metric, values in hits[p].items()
            }
            for column, name in enumerate(READERS[1:], 2)
        }
        for p in PANELS
    }
