"""Reason over independent nonnegative integer totals in one Q55 ledger.

Every fact has the key (actor, recipient, verb, item). A negative fact excludes
one exact count, leaving every other feasible count open. This module checks
the logical consequences of supplied frames. It has no source verification,
language parsing or access to model scores.
"""

from collections import defaultdict

FIELDS = ("actor", "recipient", "verb", "item")


def _atom(frame):
    if not isinstance(frame, dict):
        raise TypeError("expected a frame dictionary")
    key = tuple(frame.get(field) for field in FIELDS)
    if any(not isinstance(s, str) or not s.strip() for s in key):
        raise ValueError("expected nonblank actor, recipient, verb and item")
    if key[0].strip() == key[1].strip():
        raise ValueError("actor and recipient must differ")
    count, negative = frame.get("count"), frame.get("negative")
    if type(count) is not int or count < 0 or type(negative) is not bool:
        raise ValueError("expected a nonnegative integer count and boolean negative")
    return key, count, negative


def _least_other(excluded, avoid=None):
    # The first gap is at most len(excluded) + 1, even for huge count literals.
    value = 0
    while value in excluded or value == avoid:
        value += 1
    return value


def solve(facts: list[dict], claim: dict) -> dict:
    """Return a verdict and constructive witnesses under the ledger assumptions.

    The keys of witnesses indicate which truth values of the claim are possible.
    Each value supplies the total for the claim key. Combine it with the example
    totals of all other keys in trace.ledger for a complete feasible assignment.
    Empty witnesses indicate an inconsistent premise, even for an unrelated key.
    Fact indices are zero-based. Matching uses the exact supplied strings.
    """
    if not isinstance(facts, list):
        raise TypeError("expected a list of facts")
    target, count, negative = _atom(claim)
    groups = defaultdict(list)
    for index, fact in enumerate(facts):
        key, value, denied = _atom(fact)
        groups[key].append((index, value, denied))
    groups.setdefault(target, [])
    ledger = []
    witnesses = {}
    for key, entries in groups.items():
        positive = {n for _, n, neg in entries if not neg}
        excluded = {n for _, n, neg in entries if neg}
        if len(positive) > 1 or positive & excluded:
            example = None
        elif positive:
            example = next(iter(positive))
        else:
            example = _least_other(excluded)
        ledger.append(
            {
                "key": list(key),
                "indices": [i for i, _, _ in entries],
                "required": sorted(positive),
                "excluded": sorted(excluded),
                "example": example,
            }
        )
        if key != target or example is None:
            continue
        # Every possible total is equivalent to either count or a single
        # admissible alternative for purposes of this one query.
        if count not in excluded and (not positive or count in positive):
            witnesses["false" if negative else "true"] = count
        if not positive or count not in positive:
            other = example if example != count else _least_other(excluded, count)
            witnesses["true" if negative else "false"] = other

    if any(row["example"] is None for row in ledger):
        witnesses = {}
        prediction = "inconsistent"
    elif len(witnesses) == 2:
        prediction = "unknown"
    else:
        prediction = "supported" if "true" in witnesses else "contradicted"
    return {
        "prediction": prediction,
        "witnesses": witnesses,
        "trace": {
            "claim": {"key": list(target), "count": count, "negative": negative},
            "ledger": ledger,
        },
    }
