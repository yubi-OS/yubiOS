"""Discover across incomplete search results with optional archive recovery.

The caller authenticates a register binding the final report count, query and
available body digests. A partial register may omit records, including notices.
Only a valid, scoped receipt can reduce the set of possible worlds. The archive
is another transport route and provides no extra vote.
"""

import argparse
import json
import re
from pathlib import Path

from q59d_fixture import digest, dumps
from q59d_reader import (
    choose,
    lookup,
    parse_card,
    parse_query,
    proof_for,
    replace,
    span,
    verdict,
)


class Journal:
    """Address-only interface for a metered primary index and archive."""

    def __init__(self, search, archive, register):
        self.search = search
        self.archive = archive
        self.register = register

    def directory(self):
        if not isinstance(self.register, dict) or not isinstance(self.search, dict):
            raise TypeError("independent register unavailable")
        q = self.search.get("query")
        n = self.register.get("reports")
        approved = self.register.get("receipts")
        records = self.search.get("records")
        if (
            not isinstance(q, str)
            or digest(q) != self.register.get("query")
            or type(n) is not int
            or n not in (2, 3, 4)
            or not isinstance(records, dict)
            or not isinstance(approved, dict)
            or len(approved) > n + 5
            or any(
                not isinstance(a, str)
                or not isinstance(v, str)
                or not re.fullmatch(r"[0-9a-f]{64}", v)
                for a, v in approved.items()
            )
        ):
            raise ValueError("invalid register")
        return q, n, sorted(approved), set(records)

    def title(self, address):
        entry = self.search["records"].get(address)
        if isinstance(entry, dict) and isinstance(entry.get("title"), str):
            return entry["title"]
        return ""

    def fetch(self, address, channel):
        if channel == "archive":
            return self.archive.get(address) if isinstance(self.archive, dict) else None
        if channel != "search":
            raise ValueError("invalid source")
        entry = self.search["records"].get(address)
        return entry.get("body") if isinstance(entry, dict) else None

    def verified(self, address, body):
        return isinstance(body, dict) and digest(dumps(body)) == self.register[
            "receipts"
        ].get(address)


def citation(store, addr, channel, body, target, n):
    if not store.verified(addr, body):
        return None
    slot, val, kind = parse_card(body, target, n)
    return dict(span(addr, slot, val, kind, body), source=channel)


def acquire(store, *, budget=122, policy="rescue"):
    """Hold all unread labels open, even when a body cannot be recovered."""
    if type(budget) is not int or budget < 0 or policy not in ("subset", "rescue"):
        raise ValueError("invalid budget or policy")
    trace = []
    cites = {}
    costs = {
        "directory": 0,
        "titles": 0,
        "archive_lookup": 0,
        "attempt": 0,
        "verification": 0,
    }
    query = None
    h = ()

    def finish(reason, joint=None):
        proof = [] if joint is None else [cites[i] for i in proof_for(h)]
        return {
            "query": query,
            "policy": policy,
            "budget": budget,
            "cost": sum(costs.values()),
            "charges": costs,
            "trace": trace,
            "proof": proof,
            "reason": reason,
            "joint": None if joint is None else [list(p) for p in joint],
            "prediction": "defer" if joint is None else verdict(joint),
        }

    if budget < 2:
        return finish("budget")
    costs["directory"] = 2
    try:
        query, n, approved, hits = store.directory()
        target = parse_query(query)
    except (ValueError, TypeError) as e:
        return finish(str(e))
    h = (None,) * (n + 2)
    # The index includes only address membership until a title is purchased.
    fee = sum(a in hits for a in approved)
    if fee + 2 > budget:
        return finish("budget")
    costs["titles"] = fee
    titles = {a: store.title(a) for a in approved if a in hits}
    backup = set()
    if policy == "rescue":
        backup = set(approved) - hits
        titles.update(dict.fromkeys(backup, ""))
    decoys = 0
    while True:
        joint = lookup(h)[0]
        if joint is not None:
            return finish("certificate", joint)
        if not titles:
            return finish("insufficient checked evidence")
        # Reserve full attempt and validation cost before each request.
        balance = budget - sum(costs.values())
        feasible = {
            a: t for a, t in titles.items() if balance >= 10 + 2 * (a in backup)
        }
        if not feasible:
            return finish("budget")
        addr = choose(feasible, h, decoys, "value")
        channel = "archive" if addr in backup else "search"
        title = titles.pop(addr)
        if channel == "archive":
            costs["archive_lookup"] += 2
        costs["attempt"] += 7
        body = store.fetch(addr, channel)
        event = {"address": addr, "source": channel, "title": title}
        trace.append(event)
        if body is not None:
            costs["verification"] += 3
        try:
            c = (
                citation(store, addr, channel, body, target, n)
                if body is not None
                else None
            )
        except (ValueError, TypeError):
            return finish("unsupported registered body")
        if c is None:
            event["kind"] = "missing" if body is None else "invalid"
            if policy == "rescue" and channel == "search":
                backup.add(addr)
                titles[addr] = title
            continue
        event["kind"] = c["kind"]
        i = c["slot"]
        if i is None:
            decoys += 1
            if decoys > 3:
                return finish("excess distractors")
            continue
        if h[i] is not None:
            return finish("duplicate semantic slot")
        h = replace(h, i, c["value"])
        cites[i] = c


def discover(search, archive, register, *, budget=122, policy="rescue"):
    return acquire(Journal(search, archive, register), budget=budget, policy=policy)


def verify_proof(search, archive, register, answer):
    """Replay only the proof. No replacement, extra title or substitute evidence."""
    try:
        store = Journal(search, archive, register)
        query, n, approved, _ = store.directory()
        if query != answer["query"] or not isinstance(answer["proof"], list):
            return False
        target = parse_query(query)
        h = (None,) * (n + 2)
        for c in answer["proof"]:
            addr, channel = c["address"], c["source"]
            if addr not in approved:
                return False
            current = citation(
                store, addr, channel, store.fetch(addr, channel), target, n
            )
            if current is None or dumps(current) != dumps(c):
                return False
            i = current["slot"]
            if i is None or h[i] is not None:
                return False
            h = replace(h, i, current["value"])
        joint = lookup(h)[0]
        return (
            joint is not None
            and dumps(joint) == dumps(answer["joint"])
            and answer["prediction"] == verdict(joint)
        )
    except (KeyError, ValueError, TypeError):
        return False


def replay(search, archive, register, answer):
    try:
        result = discover(
            search, archive, register, budget=answer["budget"], policy=answer["policy"]
        )
        return dumps(result) == dumps(answer) and verify_proof(
            search, archive, register, answer
        )
    except (KeyError, TypeError, ValueError):
        return False


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("store", type=Path)
    cli.add_argument(
        "--register",
        type=Path,
        help="Independently trusted register supplied by caller",
    )
    cli.add_argument("--budget", type=int, default=122)
    cli.add_argument("--policy", choices=("subset", "rescue"), default="rescue")
    args = cli.parse_args()
    try:
        data = json.loads(args.store.read_text())
        reg = json.loads(args.register.read_text()) if args.register else None
        if not isinstance(data, dict):
            raise TypeError("unknown store")
        out = discover(
            data.get("search"),
            data.get("archive"),
            reg,
            budget=args.budget,
            policy=args.policy,
        )
    except (OSError, ValueError, TypeError) as exc:
        cli.error(str(exc))
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
