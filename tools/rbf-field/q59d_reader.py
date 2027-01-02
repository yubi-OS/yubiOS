"""Paid discovery for the bounded Q59 manifest grammar.

Only the store adapter touches unopened bodies or commitment digests.
The manifest asserts a complete journal, exactly one current or archival
notice per site, and three distractors. Serial numbers identify reports only.
"""

import itertools
import json
import math
from functools import cache

from q57_ledger import SUPPORT
from q58_ledger import _sentence
from q59d_fixture import ROOT, digest, dumps

POLICIES = ("fixed", "facts", "low_gap", "value", "value_no_titles")
BUDGETS = (42, 52, 62, 72, 82, 102)


@cache
def partitions(n):
    if n == 1:
        return ("0",)
    return tuple(p + str(i) for p in partitions(n - 1) for i in range(int(max(p)) + 2))


@cache
def complete(facts, bounds):
    """Independent of the test fixture, target and Q59 occurrence-counter oracle."""
    possible = set()
    choices = [(f,) if f < 4 else (f - 4, f - 2) for f in facts]
    for places in itertools.product(*choices):
        # Each cell encodes 2*site + direction. Direction 1 is the query.
        if any(bounds[i] and 2 * i in places and 2 * i + 1 in places for i in range(2)):
            continue
        truth = (
            (True,)
            if 1 in places
            else (False,)
            if bounds[0] and 0 in places
            else (False, True)
        )
        for partition in partitions(len(facts)):
            # Each event has one site and one direction. A unit of a
            # three-unit total is the smallest possible occurrence.
            events = [set() for _ in range(4)]
            for cell, label in zip(places, partition, strict=True):
                events[cell].add(label)
            if sum(map(len, events)) != len(set(partition)):
                continue
            if any(len(s) > (1 if bounds[k // 2] else 3) for k, s in enumerate(events)):
                continue
            possible.update((partition, t) for t in truth)
    return tuple(sorted(possible))


def replace(h, i, x):
    return h[:i] + (x,) + h[i + 1 :]


@cache
def lookup(h, denom=4):
    """Constant completion test and expected future cost for known slot locations.

    1/denom is the prior chance of a binding notice, strictly between 0 and 1.
    Empty tuple is a certified conflict. None means some answers still differ.
    """
    n = len(h) - 2
    if None not in h:
        return complete(h[:n], h[n:]), 0.0, ()
    branches = {}
    for i, v in enumerate(h):
        if v is not None:
            continue
        weights = (1 / 6,) * 6 if i < n else (1 - 1 / denom, 1 / denom)
        children = [lookup(replace(h, i, x), denom) for x in range(len(weights))]
        first = children[0][0]
        if first is not None and all(t[0] == first for t in children):
            return first, 0.0, ()
        branches[i] = math.fsum(
            p * t[1] for p, t in zip(weights, children, strict=True)
        )
    cost = 1 + min(branches.values())
    gains = tuple(cost - branches[i] if i in branches else 0.0 for i in range(n + 2))
    return None, cost, gains


def verdict(joint):
    allowed = {bit for _, bit in joint}
    return next(k for k, vals in SUPPORT.items() if vals == allowed)


def parse_query(query):
    entry = _sentence(query)
    if not entry or entry[0] != "fact":
        raise ValueError("unsupported claim")
    _, body, keys = entry
    if (
        len(keys) != 1
        or keys[0][:3] != ("Wednesday", "morning", "North")
        or body["negative"]
        or body["count"] != 3
    ):
        raise ValueError("claim outside manifest scope")
    return body, keys[0]


def parse_card(body, target, n):
    """Reduce exactly one checked sentence to a logical observation."""
    doc = body.get("text")
    parsed = _sentence(doc)
    if not parsed or set(body) != {"serial", "text"}:
        raise ValueError("unsupported record")
    q, qkey = target
    kind, attrs, keys = parsed
    key = keys[0]
    serial = body["serial"]
    if key[3:] != qkey[3:]:
        if serial is not None:
            raise ValueError("unexpected report serial")
        return None, None, "distractor"
    if kind == "fact":
        if (
            type(serial) is not int
            or not 1 <= serial <= n
            or any(k[:2] != qkey[:2] for k in keys)
            or attrs["count"] != 3
            or attrs["negative"]
        ):
            raise ValueError("out-of-scope report")
        site = 2 if len(keys) == 2 else int(key[2] == "South")
        return serial - 1, 2 * site + int(attrs["actor"] == q["actor"]), "report"
    if serial is not None or len(keys) != 1 or "license" not in attrs:
        raise ValueError("invalid notice")
    reason = "stale" if key[:2] != qkey[:2] else kind
    return n + int(key[2] == "South"), int(reason == "license"), reason


@cache
def likelihoods():
    counts = json.loads((ROOT / "calibration.json").read_text())
    totals = [sum(x) + len(counts) for x in zip(*counts.values(), strict=True)]
    return {
        title: tuple((n + 1) / t for n, t in zip(row, totals, strict=True))
        for title, row in counts.items()
    }


def posterior(title, remaining):
    """Approximate only. Other unopened titles are excluded from this local estimate."""
    likelihood = likelihoods().get(title, (1.0,) * 4)
    w = [l * n for l, n in zip(likelihood, remaining, strict=True)]
    return tuple(x / sum(w) for x in w)


def choose(titles, h, decoys, policy):
    if policy == "fixed":
        return min(titles)
    n = len(h) - 2
    remaining = (
        h[:n].count(None),
        int(h[n] is None),
        int(h[n + 1] is None),
        3 - decoys,
    )
    _, _, values = lookup(h)
    report_value = sum(values[:n]) / max(1, remaining[0])
    gain = (report_value, values[n], values[n + 1], 0.0)

    def score(addr):
        p = posterior(titles[addr], remaining)
        if policy == "facts":
            return p[0], p[1] + p[2]
        if policy == "low_gap":
            a, b, *_ = sorted(p, reverse=True)
            return b - a, 1 - p[3]
        return sum(a * b for a, b in zip(gain, p, strict=True)), 1 - p[3]

    return max(sorted(titles), key=score)


class Store:
    """Sealed record harness. An external authority must supply the inventory."""

    def __init__(self, bundle):
        self.bundle = bundle

    def inventory(self):
        if not isinstance(self.bundle, dict):
            raise TypeError("missing inventory")
        m = self.bundle.get("manifest")
        records = self.bundle.get("records")
        query = self.bundle.get("query")
        if (
            not isinstance(m, dict)
            or not isinstance(records, dict)
            or not isinstance(query, str)
        ):
            raise TypeError("missing independent inventory")
        n = m.get("reports")
        receipts = m.get("receipts")
        if (
            type(n) is not int
            or n not in (2, 3, 4)
            or not isinstance(receipts, dict)
            or m.get("query") != digest(query)
            or records.keys() != receipts.keys()
            or not all(
                isinstance(k, str) and isinstance(v, str) and len(v) == 64
                for k, v in receipts.items()
            )
            or len(records) != n + 5
        ):
            raise ValueError("inventory mismatch")
        return query, n, sorted(records)

    def title(self, addr):
        entry = self.bundle["records"][addr]
        if isinstance(entry, dict) and isinstance(entry.get("title"), str):
            return entry["title"]
        return ""

    def fetch(self, addr):
        entry = self.bundle["records"][addr]
        return entry.get("body") if isinstance(entry, dict) else None

    def verify(self, addr, body):
        return digest(dumps(body)) == self.bundle["manifest"]["receipts"][addr]


def proof_for(h):
    """Shortest proof among opened slots. Costs are already sunk."""
    seen = [i for i, v in enumerate(h) if v is not None]
    for m in range(len(seen) + 1):
        for indices in itertools.combinations(seen, m):
            partial = tuple(v if i in indices else None for i, v in enumerate(h))
            if lookup(partial)[0] is not None:
                return indices
    raise ValueError("no certificate")


def verify_proof(bundle, answer):
    """Check just the cited proof against the original store. Do not refill missing slots."""
    try:
        store = Store(bundle)
        query, n, addrs = store.inventory()
        if answer["query"] != query or answer["joint"] is None:
            return False
        target = parse_query(query)
        h = (None,) * (n + 2)
        cites = {c["address"]: c for c in answer["citations"]}
        for addr in answer["proof"]:
            body = store.fetch(addr)
            if addr not in addrs or not store.verify(addr, body):
                return False
            i, v, kind = parse_card(body, target, n)
            if i is None or h[i] is not None:
                return False
            if dumps(cites[addr]) != dumps(span(addr, i, v, kind, body)):
                return False
            h = replace(h, i, v)
        joint = lookup(h)[0]
        return (
            joint is not None
            and answer["prediction"] == verdict(joint)
            and dumps(answer["joint"]) == dumps(joint)
        )
    except (TypeError, ValueError, AttributeError, KeyError):
        return False


def span(addr, i, v, kind, body):
    return {
        "address": addr,
        "slot": i,
        "value": v,
        "kind": kind,
        "text": body["text"],
        "range": [0, len(body["text"])],
    }


def acquire(store, *, policy="value", budget=102):
    if policy not in POLICIES or type(budget) is not int or budget < 0:
        raise ValueError("invalid policy or budget")
    query = None
    trace = []
    citations = []
    costs = {"manifest": 0, "titles": 0, "retrieval": 0, "verification": 0}

    def finish(reason, joint=None):
        proof = []
        if joint is not None:
            ids = proof_for(h)
            proof = [c["address"] for c in citations if c["slot"] in ids]
        return {
            "query": query,
            "proof": proof,
            "prediction": "defer" if joint is None else verdict(joint),
            "joint": None if joint is None else [list(pair) for pair in joint],
            "reason": reason,
            "policy": policy,
            "budget": budget,
            "cost": sum(costs.values()),
            "charges": costs,
            "trace": trace,
            "citations": citations,
        }

    if budget < 2:
        return finish("budget")
    costs["manifest"] = 2
    try:
        query, n, addresses = store.inventory()
        target = parse_query(query)
    except (ValueError, TypeError) as error:
        return finish(str(error))
    h = (None,) * (n + 2)
    decoys = 0
    titles = dict.fromkeys(addresses)
    if policy not in ("fixed", "value_no_titles"):
        if budget < 2 + len(addresses):
            return finish("budget")
        costs["titles"] = len(addresses)
        titles = {a: store.title(a) for a in addresses}
    while True:
        joint = lookup(h)[0]
        if joint is not None:
            return finish("certificate", joint)
        if sum(costs.values()) + 10 > budget:
            return finish("budget")
        if not titles:
            return finish("scope mismatch")
        addr = choose(titles, h, decoys, policy)
        item = {"address": addr, "title": titles.pop(addr)}
        trace.append(item)
        costs["retrieval"] += 7
        body = store.fetch(addr)
        if body is None:
            return finish("fetch failed")
        costs["verification"] += 3
        if not isinstance(body, dict) or not store.verify(addr, body):
            return finish("invalid receipt")
        try:
            i, v, kind = parse_card(body, target, n)
        except (ValueError, TypeError) as error:
            return finish(str(error))
        item["kind"] = kind
        if i is None:
            decoys += 1
            if decoys > 3:
                return finish("excess distractors")
            continue
        if h[i] is not None:
            return finish("duplicate slot")
        h = replace(h, i, v)
        citations.append(span(addr, i, v, kind, body))


def discover(bundle, *, policy="value", budget=102):
    return acquire(Store(bundle), policy=policy, budget=budget)


def replay(bundle, answer):
    if not isinstance(answer, dict) or answer.get("reason") != "certificate":
        return False
    try:
        result = discover(bundle, policy=answer["policy"], budget=answer["budget"])
    except (ValueError, TypeError, KeyError):
        return False
    return dumps(result) == dumps(answer)
