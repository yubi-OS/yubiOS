"""Private custodian CLI for OMN-259. Emits counts and commitments only."""

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

GUIDE = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q66d/ANNOTATION.md"
SEED = "ssm-q66d-2027-01-01"
STATES = {"asserted", "absence", "missing", "defer", "reported", "planned", "conflict"}
FIELDS = (
    "span",
    "identity",
    "owner",
    "actor",
    "recipient",
    "verb",
    "sense",
    "item",
    "count",
    "negative",
    "day",
    "anchor",
    "scope",
)
SOURCE = {
    "id",
    "text",
    "collection",
    "authors",
    "cluster",
    "links",
    "license_sha256",
    "origin",
    "consent",
}


def require(ok, what):
    if not ok:
        raise ValueError(what)


def digest(record):
    return hashlib.sha256(
        json.dumps(
            record, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    ).hexdigest()


def ident(x):
    return (
        isinstance(x, str)
        and x == x.strip()
        and x.casefold() not in {"", "unknown", "none", "?"}
    )


def sample(pool):
    """Verify the private eligibility inventory and freeze two 100-report draws."""
    by_key = {}
    selected = []
    seen = set()
    require(isinstance(pool, list), "inventory")
    for row in pool:
        require(
            set(row) == SOURCE
            and ident(row["id"])
            and ident(row["cluster"])
            and row["collection"] in {"A", "B"},
            "document schema",
        )
        require(
            row["origin"] == "human"
            and row["consent"] == "private-study-and-aggregate"
            and re.fullmatch(r"[a-f0-9]{64}", row["license_sha256"]),
            "rights",
        )
        require(isinstance(row["text"], str) and row["text"].strip(), "missing source")
        for k in ("authors", "links"):
            require(
                isinstance(row[k], list) and row[k] and all(ident(x) for x in row[k]),
                "provenance",
            )
        for k in [
            ("id", row["id"].casefold()),
            ("text", " ".join(row["text"].split()).casefold()),
        ]:
            require(k not in seen, "duplicate document")
            seen.add(k)
        for field in ("authors", "links"):
            for x in row[field]:
                pair = (row["collection"], row["cluster"].casefold())
                require(
                    by_key.setdefault((field, x.casefold()), pair) == pair,
                    "split provenance",
                )
        cluster = row["cluster"].casefold()
        require(
            by_key.setdefault(("cluster", cluster), row["collection"])
            == row["collection"],
            "shared cluster",
        )
    for collection in ("A", "B"):
        rows = sorted(
            (r for r in pool if r["collection"] == collection),
            key=lambda r: digest([SEED, r["collection"], r["id"]]),
        )[:100]
        require(
            len(rows) == 100 and len({r["cluster"].casefold() for r in rows}) >= 30,
            "sampling shortfall",
        )
        selected.extend(rows)
    return selected


def span(x, n):
    return (
        isinstance(x, list)
        and len(x) == 2
        and all(type(i) is int for i in x)
        and 0 <= x[0] < x[1] <= n
    )


def validate(row, label):
    n = len(row["text"])
    require(
        set(label) == {"state", "events", "evidence", "alternatives"}
        and label["state"] in STATES,
        "label schema",
    )
    events = label["events"]
    require(
        isinstance(events, list)
        and bool(events) == (label["state"] in {"asserted", "conflict"}),
        "event state",
    )
    require(
        isinstance(label["evidence"], list)
        and all(span(x, n) for x in label["evidence"])
        and (label["evidence"] or label["state"] == "missing"),
        "evidence",
    )
    require(
        isinstance(label["alternatives"], list)
        and all(ident(x) for x in label["alternatives"]),
        "alternatives",
    )
    require(
        label["state"] not in {"defer", "conflict"} or label["alternatives"],
        "unresolved alternatives",
    )
    for e in events:
        require(set(e) == set(FIELDS) and span(e["span"], n), "predicate span")
        require(
            all(
                ident(e[k])
                for k in (
                    "identity",
                    "owner",
                    "actor",
                    "recipient",
                    "verb",
                    "sense",
                    "item",
                    "scope",
                )
            ),
            "roles",
        )
        require(
            type(e["negative"]) is bool
            and (e["count"] is None or type(e["count"]) is int and e["count"] >= 0),
            "sign or quantity",
        )
        for k in ("day", "anchor"):
            v = e[k]
            require(
                v in (None, "unknown")
                or isinstance(v, str)
                and date.fromisoformat(v).isoformat() == v,
                "day",
            )
    require(len({digest(e) for e in events}) == len(events), "duplicate event")
    if label["state"] == "conflict":
        require(len(events) >= 2, "conflict needs competing claims")


def bag(label, fields=FIELDS):
    return Counter(digest([e[k] for k in fields]) for e in label["events"])


def agreement(pairs):
    n = len(pairs)
    require(n, "empty agreement panel")
    a, b = (Counter(pair[i]["state"] for pair in pairs) for i in (0, 1))
    same = sum(x["state"] == y["state"] for x, y in pairs)
    chance = sum(a[k] * b[k] for k in STATES)
    common = left = right = exact = nonempty = nonempty_exact = 0
    disagreements = Counter()
    for x, y in pairs:
        g, p = bag(x), bag(y)
        common += (g & p).total()
        left += g.total()
        right += p.total()
        ok = x["state"] == y["state"] and g == p
        exact += ok
        if g or p:
            nonempty += 1
            nonempty_exact += ok
        for field in FIELDS:
            disagreements[field] += int(
                bag(x, ("span", field)) != bag(y, ("span", field))
            )
    return {
        "documents": n,
        "first_states": dict(a),
        "second_states": dict(b),
        "same_state": same,
        "confusion": dict(Counter(f"{x['state']} -> {y['state']}" for x, y in pairs)),
        "raw": same / n,
        "kappa": (n * same - chance) / (n * n - chance) if chance < n * n else None,
        "document_exact": exact,
        "nonempty": nonempty,
        "nonempty_exact": nonempty_exact,
        "events": [left, right],
        "strict_matches": common,
        "event_f1": 2 * common / (left + right) if left + right else None,
        "field_disagreements": dict(disagreements),
    }


def freeze(pool):
    rows = sample(pool)
    return {
        "inventory": digest(sorted(pool, key=lambda r: r["id"])),
        "sample": digest(rows),
        "guide": hashlib.sha256(GUIDE.read_bytes()).hexdigest(),
    }


def intake(pool, first, second, resolution=None):
    rows = sample(pool)
    frozen = freeze(pool)
    ids = {r["id"] for r in rows}
    seen = set()

    def check(packet, fields):
        require(
            set(packet) == {"custodian_freeze", "human", "blind", "reviewer", *fields}
            and packet["custodian_freeze"] == frozen,
            "unbound review",
        )
        require(
            packet["human"] is True
            and packet["blind"] is True
            and ident(packet["reviewer"]),
            "review declaration",
        )
        r = packet["reviewer"].casefold()
        require(r not in seen, "same reviewer")
        seen.add(r)

    for packet in (first, second):
        check(packet, {"labels"})
        require(set(packet["labels"]) == ids, "incomplete labels")
        for row in rows:
            validate(row, packet["labels"][row["id"]])
    pairs = {i: (first["labels"][i], second["labels"][i]) for i in ids}
    output = {
        c: agreement([pairs[r["id"]] for r in rows if r["collection"] == c])
        for c in ("A", "B")
    }
    disputes = {i for i, (a, b) in pairs.items() if digest(a) != digest(b)}
    passes = [digest(first), digest(second)]
    output.update(
        freeze=frozen, passes=passes, disputes=len(disputes), adjudicated=False
    )
    if resolution is not None:
        check(resolution, {"passes", "decisions"})
        require(
            resolution["passes"] == passes and set(resolution["decisions"]) == disputes,
            "unresolved or altered reviews",
        )
        final = dict(first["labels"])
        for row in rows:
            i = row["id"]
            if i in disputes:
                decision = resolution["decisions"][i]
                require(
                    set(decision) == {"reason", "label"} and ident(decision["reason"]),
                    "adjudication reason",
                )
                validate(row, decision["label"])
                final[i] = decision["label"]
        output.update(
            adjudicated=True, adjudication=digest(resolution), gold=digest(final)
        )
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("reviews", type=Path, nargs="*")
    args = parser.parse_args()
    inventory = json.loads(args.inventory.read_bytes())
    if not args.reviews:
        report = freeze(inventory)
    else:
        require(
            len(args.reviews) in (2, 3), "supply two reviews and optional resolution"
        )
        report = intake(inventory, *(json.loads(p.read_bytes()) for p in args.reviews))
    print(json.dumps(report, indent=2, sort_keys=True))
