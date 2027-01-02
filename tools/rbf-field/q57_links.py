"""Post-seal diagnostics only. Labels never select clusters or change decisions.

Membership metrics use the partition induced on identifiable rows inside each
pool. A second, strict count rejects matches contaminated by unresolved rows.
The hidden and disputed reports are evaluated for preservation, not identity.
"""

import re
from collections import Counter, defaultdict
from itertools import combinations

import numpy as np

UNRESOLVED = frozenset(("hidden", "dispute"))


def _ratio(a, b):
    return float(a / b) if b else None


def _blocks(labels, ids):
    groups = defaultdict(set)
    for i in ids:
        groups[labels[i]].add(i)
    return {frozenset(group) for group in groups.values()}


def _membership(pool, labels, ids):
    truth = _blocks([r["event"] for r in pool], ids)
    predicted = _blocks(labels, ids)
    complete = _blocks(labels, range(len(pool)))
    exact = truth & predicted
    return Counter(
        {
            "reports": len(ids),
            "events": len(truth),
            "clusters": len(predicted),
            "exact": len(exact),
            "exact_without_unresolved": len(exact & complete),
            "exact_and_all_fields": sum(
                all(pool[i]["output"] == pool[i]["gold"] for i in group)
                for group in exact
            ),
            "split_events": sum(
                sum(not g.isdisjoint(h) for h in predicted) > 1 for g in truth
            ),
            "merged_clusters": sum(
                sum(not g.isdisjoint(h) for h in truth) > 1 for g in predicted
            ),
            "actual_singletons": sum(len(g) == 1 for g in truth),
            "predicted_singletons": sum(len(g) == 1 for g in predicted),
            "correct_singletons": sum(len(g) == 1 for g in exact),
        }
    )


def _edges(prediction, n):
    result = {}
    for i, j, p in prediction["edges"]:
        i, j = sorted((i, j))
        p = float(p)
        if not 0 <= i < j < n or not 0 <= p <= 1 or (i, j) in result:
            raise ValueError("invalid, non-probability or duplicate retrieved edge")
        result[i, j] = p
    return result


def _roles(f):
    return (f["actor"], f["recipient"]) if f else None


def _ambiguous(pool, labels, family):
    ids = [i for i, r in enumerate(pool) if r["family"] == family]
    c = Counter(
        {
            "reports": len(ids),
            "pairs": 0,
            "joined": 0,
            "opposing_claims": 0,
            "rendered_same_direction": 0,
            "preserved_both_roles": 0,
            "both_complete": 0,
        }
    )
    for i, j in combinations(ids, 2):
        a, b = pool[i], pool[j]
        if a["scenario"] != b["scenario"]:
            continue
        c["pairs"] += 1
        c["joined"] += int(labels[i] == labels[j])
        f, g = a["output"], b["output"]
        c["both_complete"] += int(f == a["gold"] and g == b["gold"])
        c["preserved_both_roles"] += int(
            _roles(f) == _roles(a["gold"]) and _roles(g) == _roles(b["gold"])
        )
        if _roles(a["gold"]) == _roles(b["gold"])[::-1]:
            c["opposing_claims"] += 1
            c["rendered_same_direction"] += int(
                f is not None and g is not None and _roles(f) == _roles(g)
            )
    return c


def _shortcut(a, b, c):
    x, y = a["gold"], b["gold"]
    if set(_roles(x)) != set(_roles(y)) or any(
        x[k] != y[k] for k in ("verb", "item", "count")
    ):
        return

    def tokens(r):
        return re.findall("[a-z0-9]+", r["text"].lower())

    left, right = tokens(a), tokens(b)
    reverse = x["actor"] != y["actor"]
    rule = len(left) == len(right) and sum(u != v for u, v in zip(left, right)) == 2
    c["pairs"] += 1
    c["correct"] += int(rule == reverse)
    c["always_equal_correct"] += int(not reverse)
    c["two_positions"] += int(rule)


def _collision(a, b, paid, c):
    """Observe all distinct-event pairs, then the identical-gold subset."""
    same = a["text"] == b["text"]
    out = bool(a["caption"] and b["caption"] and a["caption"] == b["caption"])
    clocks = bool(a.get("time") and b.get("time"))
    split_by_time = clocks and a["time"] != b["time"]
    c["pairs"] += 1
    c["source_equal"] += int(same)
    c["missing_caption"] += int(not a["caption"] or not b["caption"])
    c["caption_equal"] += int(out)
    c["new_collision"] += int(out and not same)
    c["lost_collision"] += int(same and not out and bool(a["caption"] and b["caption"]))
    c["both_frames_present"] += int(a["output"] is not None and b["output"] is not None)
    c["decoded_frame_equal"] += int(
        a["output"] is not None and a["output"] == b["output"]
    )
    c["both_times_bought"] += int(paid and clocks)
    # Unequal access to a timestamp is not evidence of distinct occurrences.
    c["caption_collision_after_purchase"] += int(out and not (paid and split_by_time))
    c["caption_collision_full_time"] += int(out and not split_by_time)


def _interval(rows, numerator, denominator, draws):
    totals = np.array([[r[numerator], r[denominator]] for r in rows])[draws].sum(axis=1)
    valid = totals[:, 1] > 0
    if not valid.any():
        return None
    rates = totals[valid, 0] / totals[valid, 1]
    return np.quantile(rates, [0.025, 0.975]).tolist()


def evaluate(pools, predictions):
    """Score link probabilities before thresholding and partitions after it."""
    if not pools:
        raise ValueError("expected at least one pool")
    by_pool = []
    all_pairs = Counter()
    repeated = Counter()
    shortcut = Counter()
    guard = {k: Counter() for k in sorted(UNRESOLVED)}
    for pool, pred in zip(pools, predictions, strict=True):
        labels = pred["labels"]
        if len(pool) != len(labels):
            raise ValueError("one label required per input")
        edges = _edges(pred, len(pool))
        ids = [
            i
            for i, r in enumerate(pool)
            if r["family"] not in UNRESOLVED and not r.get("unknown", False)
        ]
        bought = set(pred["bought"])
        count = _membership(pool, labels, ids)
        for family, counter in guard.items():
            counter.update(_ambiguous(pool, labels, family))
        for i, j in combinations(ids, 2):
            a, b = pool[i], pool[j]
            actual = a["event"] == b["event"]
            joined = labels[i] == labels[j]
            count["links"] += int(actual)
            count["joined"] += int(joined)
            count["true_links"] += int(actual and joined)
            if (i, j) in edges:
                p = edges[i, j]
                count["retrieved"] += 1
                count["retrieved_true"] += int(actual)
                count["squared_error"] += (p - int(actual)) ** 2
                count["threshold_disagrees_with_partition"] += int(
                    (p > pred["cut"]) != joined
                )
            _shortcut(a, b, shortcut)
            if not actual:
                paid = i in bought and j in bought
                _collision(a, b, paid, all_pairs)
                if a["gold"] == b["gold"]:
                    _collision(a, b, paid, repeated)
        by_pool.append(count)
    total = Counter()
    for r in by_pool:
        total.update(r)
    draws = np.random.default_rng(57043).integers(
        len(by_pool), size=(10000, len(by_pool))
    )
    summary = {
        k: total[k]
        for k in (
            "reports",
            "events",
            "clusters",
            "exact",
            "exact_without_unresolved",
            "exact_and_all_fields",
            "split_events",
            "merged_clusters",
            "actual_singletons",
            "predicted_singletons",
            "correct_singletons",
            "links",
            "joined",
            "true_links",
            "retrieved",
            "retrieved_true",
            "threshold_disagrees_with_partition",
        )
    }
    for name, num, den in (
        ("cluster_precision", "exact", "clusters"),
        ("cluster_recall", "exact", "events"),
        ("link_precision", "true_links", "joined"),
        ("link_recall", "true_links", "links"),
        ("no_match_precision", "correct_singletons", "predicted_singletons"),
        ("no_match_recall", "correct_singletons", "actual_singletons"),
        ("retrieved_brier", "squared_error", "retrieved"),
    ):
        summary[name] = _ratio(total[num], total[den])
    for c in (all_pairs, repeated):
        c["caption_collision_rate"] = _ratio(c["caption_equal"], c["pairs"])
    return {
        "identifiable": summary,
        "pool_95": {
            key: _interval(by_pool, num, den, draws)
            for key, num, den in (
                ("exact_recall", "exact", "events"),
                ("link_precision", "true_links", "joined"),
                ("link_recall", "true_links", "links"),
            )
        },
        "unresolved": {k: dict(v) for k, v in guard.items()},
        "distinct_event_pairs": dict(all_pairs),
        "distinct_same_six_fields": dict(repeated),
        "two_position_parity": dict(shortcut),
    }
