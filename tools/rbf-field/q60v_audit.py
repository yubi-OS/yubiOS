"""Audit public Q60 validation choices without the fitting or scoring code."""

import hashlib
import json
from collections import Counter
from functools import lru_cache
from itertools import product
from operator import itemgetter
from pathlib import Path

from q55_frames import FIELDS, VALUES
from q55b_generate import parse

KINDS = ("solo", "evening", "plan_yes", "plan_no", "morning_first", "evening_first")
WIDTHS = (9, 13)
ARMS = {f"{a}_{w}": w for w in WIDTHS for a in ("base", "q56", "q60", "mix")}
roles = itemgetter("actor", "recipient")
frame = lru_cache(maxsize=8192)(parse)


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def _check_targets(row):
    morning, evening = row["morning"], row["evening"]
    dual = row["kind"] in ("morning_first", "evening_first")
    if (morning is not None, evening is not None) != (
        row["kind"] != "evening",
        dual or row["kind"] == "evening",
    ):
        raise ValueError("clock coverage")
    for fact in (morning, evening):
        if fact is None:
            continue
        if (
            not isinstance(fact, dict)
            or fact.keys() != set(FIELDS)
            or type(fact["negative"]) is not bool
            or type(fact["count"]) is not int
            or any(fact[k] not in choices for k, choices in zip(FIELDS, VALUES))
            or fact["actor"] == fact["recipient"]
            or "/".join(sorted(roles(fact))) != row["group"]
        ):
            raise ValueError("invalid fact or dyad")
    if dual and (
        roles(morning) != roles(evening)[::-1]
        or any(morning[k] == evening[k] for k in ("verb", "count", "item"))
    ):
        raise ValueError("invalid paired transfers")


def _choices(menu, picks):
    if (
        not isinstance(menu, list)
        or len(menu) > 13
        or not all(isinstance(t, str) for t in menu)
        or len(set(menu)) != len(menu)
        or not isinstance(picks, dict)
        or picks.keys() != ARMS.keys()
    ):
        raise ValueError("invalid menu or arms")
    if len(menu) < 13:
        if any(j is not None for j in picks.values()):
            raise ValueError("non-event selection")
        return [], dict.fromkeys(ARMS)
    if any(type(j) is not int or not 0 <= j < ARMS[a] for a, j in picks.items()):
        raise ValueError("index outside assigned menu")
    options = [frame(s) for s in menu]
    if None in options:
        raise ValueError("unparseable event caption")
    pred = {a: options[j] for a, j in picks.items()}
    for w in WIDTHS:
        if roles(pred[f"mix_{w}"]) != roles(pred[f"q56_{w}"]):
            raise ValueError("mix changed Q56 roles")
    return options, pred


def _contrast(deltas, repairs, harms, views=1):
    # All assignments, including zero effects and both tails at equality.
    threshold = abs(sum(deltas))
    extreme = sum(
        abs(sum(d * s for d, s in zip(deltas, signs))) >= threshold
        for signs in product((-1, 1), repeat=len(deltas))
    )
    return {
        "dyad_deltas": deltas,
        "repairs": repairs,
        "harms": harms,
        "difference_pp": 100 * sum(deltas) / (48 * len(deltas) * views),
        "sign_flip_two_sided": extreme / (2 ** len(deltas)),
    }


def _families(kinds):
    """Flip whole dyads, keeping repeated views together in each family."""
    out = {}
    for name, views in (
        ("solo", ("solo",)),
        ("proposal", ("plan_yes", "plan_no")),
        ("dual", ("morning_first", "evening_first")),
    ):
        parts = [kinds[k]["mix_13_vs_q56_13"] for k in views]
        dyads = zip(*(p["dyad_deltas"] for p in parts), strict=True)
        out[name] = _contrast(
            [sum(d) for d in dyads],
            sum(p["repairs"] for p in parts),
            sum(p["harms"] for p in parts),
            len(views),
        )
    return out


def _check_views(rows):
    """Check views as multisets so that input order cannot hide missing facts."""
    for row in rows:
        _check_targets(row)
    fields = itemgetter(*FIELDS)
    for clocks in (("morning",), ("evening",), ("morning", "evening")):
        by_kind = {}
        for row in rows:
            if all(row[clock] for clock in clocks):
                facts = tuple(fields(row[clock]) for clock in clocks)
                by_kind.setdefault(row["kind"], Counter())[facts] += 1
        first = next(iter(by_kind.values()))
        if any(counts != first for counts in by_kind.values()):
            raise ValueError("changed facts across contexts")


def _summarize(entries, groups):
    offered = {str(w): 0 for w in WIDTHS}
    keys = ("direction", "verb", "polarity", "payload", "fact", "other_fact")
    arms = {a: dict.fromkeys(keys, 0) for a in ARMS}
    deltas = Counter()
    non_event = repairs = harms = 0
    for row, menu, picks in entries:
        dual = row["morning"] is not None and row["evening"] is not None
        target = row["morning"] or row["evening"]
        other = row["evening"] if dual else None
        options, preds = _choices(menu, picks)
        if not options:
            non_event += 1
            continue
        for w in WIDTHS:
            offered[str(w)] += target in options[:w]
        for arm, f in preds.items():
            hits = arms[arm]
            hits["direction"] += roles(f) == roles(target)
            hits["verb"] += f["verb"] == target["verb"]
            hits["polarity"] += f["negative"] == target["negative"]
            hits["payload"] += (f["count"], f["item"]) == (
                target["count"],
                target["item"],
            )
            hits["fact"] += f == target
            hits["other_fact"] += f == other
        delta = (preds["mix_13"] == target) - (preds["q56_13"] == target)
        deltas[row["group"]] += delta
        repairs += delta > 0
        harms += delta < 0
    return {
        "rows": len(entries),
        "non_event": non_event,
        "offered": offered,
        "arms": arms,
        "mix_13_vs_q56_13": _contrast([deltas[g] for g in groups], repairs, harms),
    }


def report(folder):
    """Count the morning fact except on evening-only inputs. Retain all misses."""

    def read(name):
        with (Path(folder) / (name + ".json")).open(encoding="utf-8") as f:
            return json.load(f, object_pairs_hook=_unique)

    rows, menus, selected = map(read, ("panel", "menu", "selected"))
    groups = sorted({r["group"] for r in rows})
    counts = Counter((r["group"], r["kind"]) for r in rows)
    if (
        len(groups) != 8
        or len({p for g in groups for p in g.split("/")}) != 16
        or counts != dict.fromkeys(product(groups, KINDS), 48)
    ):
        raise ValueError("unbalanced validation panel")
    digests = [hashlib.sha256(r["text"].encode()).hexdigest() for r in rows]
    if (
        len({r["id"] for r in rows}) != len(rows)
        or len(set(digests)) != len(rows)
        or set(digests) != menus.keys()
        or menus.keys() != selected.keys()
    ):
        raise ValueError("duplicate identity or missing coverage")
    _check_views(rows)
    by_kind = {k: [] for k in KINDS}
    for row, key in zip(rows, digests):
        by_kind[row["kind"]].append((row, menus[key], selected[key]))
    kinds = {k: _summarize(entries, groups) for k, entries in by_kind.items()}
    return {
        "rows": len(rows),
        "groups": groups,
        "kinds": kinds,
        "families": _families(kinds),
    }
