"""Controlled English to scoped Q56 ledgers. No pair or occurrence IDs at input.

Each fact reports an exact shift total or excludes that total. The source binder
assigns a possible shift to each mention and enumerates alternatives. The
evidence spans can support a direction exclusion, never a rewrite of a report.
"""

import itertools
import math
import re
from collections import Counter

from q55_frames import PAST
from q56v_ledger import predict

METHOD = {"free": "independent", "conditional": "scoped", "global": "global"}
SHIFT_LIMIT = "At most one handoff occurred during this shift."
NOUN = {
    "send": "shipment",
    "mail": "mailing",
    "sell": "sale",
    "lend": "loan",
    "give": "gift",
    "show": "display",
}
PART = {**PAST, "give": "given", "show": "shown"}
TIME = r"(?P<day>Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday) (?P<when>morning|afternoon|morning or afternoon)"
A, B = r"(?P<a>[A-Z][a-z]{1,31})", r"(?P<b>[A-Z][a-z]{1,31})"
ITEM = r"(?P<item>[a-z]{1,40})"
QUANTITY = rf"(?P<count>0|[1-9][0-9]{{0,8}}) {ITEM}"
ACTIVE = rf"{A} (?P<verb>[a-z]+|did not [a-z]+) exactly {QUANTITY} to {B}"
PASSIVE = rf"(?P<quantifier>Exactly|It is false that exactly) {QUANTITY} were (?P<verb>[a-z]+) to {B} by {A}"
HANDOFF = rf"(?P<noun>[a-z]+) of {ITEM} between {A} and {B}"
SENTENCES = [
    (re.compile(rf"On {TIME}, {ACTIVE}\."), "active"),
    (re.compile(rf"{PASSIVE} on {TIME}\."), "passive"),
    (
        re.compile(rf"On {TIME}, there was (?P<limit>at most one) {HANDOFF}\."),
        "rule",
    ),
    (
        re.compile(
            rf"(?P<limit>No more than one|More than one) {HANDOFF} (?P<status>occurred|was possible|was planned) on {TIME}\."
        ),
        "rule",
    ),
    (
        re.compile(rf"On {TIME}, (?P<limit>more than one) {HANDOFF} was possible\."),
        "rule",
    ),
]
ACTIVE_VERBS = {v: (k, False) for k, v in PAST.items()} | {
    "did not " + k: (k, True) for k in PAST
}
PASSIVE_VERBS = {v: (k, False) for k, v in PART.items()}
ACTIONS = {v: k for k, v in NOUN.items()}
SUPPORT = {
    "supported": {True},
    "contradicted": {False},
    "unknown": {True, False},
    "inconsistent": set(),
}


def judge(facts, claim, context, policy):
    """A single-window diagnostic on decoded frames, conditional on their content.

    The caller provides frames concerning this shift. No conclusion about other
    shifts is licensed. Unexpected context never activates a conditional lock.
    """
    if policy not in METHOD:
        raise ValueError("unknown direction policy")
    # This diagnostic has a single keyed ledger. A global bound across
    # different pairs, actions or items needs a joint count model.
    keys = {
        (tuple(sorted((f["actor"], f["recipient"]))), f["verb"], f["item"])
        for f in [*facts, claim]
    }
    if policy == "conditional" and context == SHIFT_LIMIT and len(keys) != 1:
        return "defer"
    allowed = {"shift"} if context == SHIFT_LIMIT else set()
    return predict(
        [dict(f, scope="shift") for f in facts],
        dict(claim, scope="shift"),
        allowed,
        METHOD[policy],
    )


def _parse(text):
    """Full-string match excludes conditionals, embedded quotations and modifiers."""
    if not isinstance(text, str) or len(text) > 300:
        return None
    for regex, kind in SENTENCES:
        match = regex.fullmatch(text)
        if not match:
            continue
        d = match.groupdict()
        if d["a"] == d["b"]:
            return None
        times = d["when"].split(" or ")
        if kind == "rule":
            verb = ACTIONS.get(d["noun"])
            if verb is None or len(times) != 1:
                return None
            licensed = d["limit"] == "at most one" or (
                d["limit"] == "No more than one" and d.get("status") == "occurred"
            )
            if d.get("status") and (d["limit"], d["status"]) not in [
                ("No more than one", "occurred"),
                ("No more than one", "was planned"),
                ("More than one", "was possible"),
            ]:
                return None
            body = {"license": licensed}
        else:
            table = ACTIVE_VERBS if kind == "active" else PASSIVE_VERBS
            if d["verb"] not in table:
                return None
            verb, negative = table[d["verb"]]
            if kind == "passive":
                negative = d["quantifier"] == "It is false that exactly"
            body = {
                "actor": d["a"],
                "recipient": d["b"],
                "verb": verb,
                "count": int(d["count"]),
                "item": d["item"],
                "negative": negative,
            }
        # Aggregate only the same pair, item and action within the same window.
        a, b = sorted([d["a"], d["b"]])
        keys = [(d["day"], w, a, b, verb, d["item"]) for w in times]
        return body, keys


def read(lines, query, policy="conditional", budget=256):
    """Read full sentences. Preserve input offsets in the newline-joined source.

    Ambiguous reports refer to one unspecified shift. The query must refer to
    a particular shift. Unsupported input and incomplete search both defer.
    """
    if policy not in METHOD:
        raise ValueError("unknown direction policy")
    outcome = {"prediction": "defer", "spans": [], "bindings": {}}
    target = _parse(query)
    if target is None or "license" in target[0] or len(target[1]) != 1:
        return dict(outcome, reason="unsupported query")
    claim = {**target[0], "scope": target[1][0]}
    outcome["query_key"] = claim["scope"]
    certified = set()
    choices = []
    offset = 0
    for line in lines:
        parsed = _parse(line)
        if parsed is None:
            return dict(outcome, reason="unsupported sentence", offset=offset)
        row, keys = parsed
        if "license" in row:
            if row["license"]:
                certified.add(keys[0])
            tag = "license" if row["license"] else "no license"
        else:
            choices.append([dict(row, scope=k) for k in keys])
            tag = "denial" if row["negative"] else "assertion"
        outcome["spans"].append(
            {
                "range": [offset, offset + len(line)],
                "kind": tag,
                "keys": keys,
                "parsed": row,
            }
        )
        offset += len(line) + 1
    if math.prod(map(len, choices)) > budget:
        return dict(outcome, reason="binding budget exhausted")
    feasible = set()
    labels = Counter()
    for assignment in itertools.product(*choices):
        result = predict(list(assignment), claim, certified, METHOD[policy])
        labels[result] += 1
        feasible.update(SUPPORT[result])
    outcome["bindings"] = dict(labels)
    outcome["prediction"] = next(k for k, v in SUPPORT.items() if v == feasible)
    return outcome
