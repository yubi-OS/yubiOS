"""Exact logic controls for a direction mutex, separate from decoding.

A trusted caller can certify a scope as covering at most one transfer of the
specified item and kind between a given pair. This is external metadata.
Unidentified rows share an ordinary Q55 ledger. No scope implies existence.
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from q55_logic import solve

POLICIES = ("q55", "independent", "global", "scoped")


def feasible(rows, certified, policy):
    """An independent total is forced positive iff its least witness exceeds zero."""
    ledgers = defaultdict(list)
    for row in rows:
        ledgers[row.get("scope")].append(row)
    locks = set()
    for scope, facts in ledgers.items():
        report = solve(facts, facts[0])
        if report["prediction"] == "inconsistent":
            return False
        if policy == "independent" or (
            policy == "scoped" and (scope is None or scope not in certified)
        ):
            continue
        lock = scope if policy == "scoped" else None
        for entry in report["trace"]["ledger"]:
            if entry["example"] > 0:
                a, b, verb, item = entry["key"]
                if (lock, b, a, verb, item) in locks:
                    return False
                locks.add((lock, a, b, verb, item))
    # All remaining totals may be zero simultaneously.
    return True


def predict(facts, claim, certified, policy):
    """Classify a query by checking the feasibility of both truth values."""
    if policy not in POLICIES:
        raise ValueError("unknown mutex policy")
    if policy == "q55":
        return solve(facts, claim)["prediction"]
    opposite = {**claim, "negative": not claim["negative"]}
    yes = feasible([*facts, claim], certified, policy)
    no = feasible([*facts, opposite], certified, policy)
    if yes and no:
        return "unknown"
    if yes:
        return "supported"
    return "contradicted" if no else "inconsistent"


def atom(scope, direction, count=3, negative=False):
    a, b = direction
    return {
        "actor": a,
        "recipient": b,
        "item": "maps",
        "verb": "send",
        "count": count,
        "negative": negative,
        "scope": scope,
    }


def cases():
    """Hand-labelled controls. Only E1 and E2 are certified single-transfer scopes."""
    u, v = atom(None, "AB"), atom(None, "BA")
    a, b = atom("E1", "AB"), atom("E1", "BA")
    c, d = atom("E2", "AB"), atom("E2", "BA")
    log_a, log_b = atom("log", "AB"), atom("log", "BA")
    deny_a = atom("E1", "AB", negative=True)
    deny_b = atom("E1", "BA", negative=True)
    return [
        ([], b, "unknown", "A scope identifier alone supplies no evidence."),
        ([u], v, "unknown", "An unspecified transfer permits a return transfer."),
        ([u, v], v, "supported", "Unscoped reciprocal transfers can coexist."),
        ([log_a], log_b, "unknown", "One document can describe multiple transfers."),
        ([log_a, log_b], log_a, "supported", "The log records two actual directions."),
        ([a], d, "unknown", "E1 cannot settle a reverse claim about E2."),
        ([a, d], d, "supported", "E2 explicitly records a return after E1."),
        ([a], c, "unknown", "Repeating the names does not identify E2."),
        (
            [a, atom("E2", "AB", 7)],
            a,
            "supported",
            "Different events can have different totals.",
        ),
        ([a], b, "contradicted", "E1 cannot transfer three maps both ways."),
        ([a], deny_b, "supported", "The reverse total in E1 must be zero."),
        (
            [a],
            atom("E1", "BA", 7),
            "contradicted",
            "Changing the count cannot free the reverse role.",
        ),
        (
            [a, b],
            a,
            "inconsistent",
            "Both roles are asserted for the same single transfer.",
        ),
        (
            [a, b],
            c,
            "inconsistent",
            "The conflict in E1 invalidates the whole premise.",
        ),
        (
            [deny_a],
            b,
            "unknown",
            "Excluding three allows either zero or another count.",
        ),
        ([deny_a], a, "contradicted", "Explicit denial excludes this exact count."),
        (
            [deny_a, deny_b],
            deny_b,
            "supported",
            "Neither direction must have total three.",
        ),
        (
            [atom("E1", "AB", 0)],
            b,
            "unknown",
            "A zero total leaves the other direction open.",
        ),
        (
            [atom("E1", "AB", 0, True)],
            b,
            "contradicted",
            "Excluding zero forces a positive forward total.",
        ),
        (
            [a, deny_a],
            a,
            "inconsistent",
            "An assertion and its denial conflict directly.",
        ),
        ([a, a], a, "supported", "Repeated evidence for one transfer is compatible."),
        (
            [a],
            atom("E1", "AB", 7),
            "contradicted",
            "One directed total cannot equal three and seven.",
        ),
    ]


def report():
    certified = {"E1", "E2"}
    examples = []
    for facts, claim, label, reason in cases():
        calls = {p: predict(facts, claim, certified, p) for p in POLICIES}
        examples.append(
            {
                "facts": facts,
                "claim": claim,
                "expected": label,
                "reason": reason,
                "predictions": calls,
            }
        )
    scores = {}
    for policy in POLICIES:
        wrong = Counter(
            (r["expected"], r["predictions"][policy])
            for r in examples
            if r["predictions"][policy] != r["expected"]
        )
        scores[policy] = {
            "correct": len(examples) - sum(wrong.values()),
            "errors": {f"{x} to {y}": n for (x, y), n in sorted(wrong.items())},
        }
    return {
        "kind": "Constructed logic checks with supplied scopes and exact frames. No learned predictions.",
        "certified": sorted(certified),
        "restriction": "At most one positive direction per unordered pair, verb and item inside a certified scope. The global control ignores these scope boundaries for exclusion.",
        "n": len(examples),
        "scores": scores,
        "cases": examples,
    }


if __name__ == "__main__":
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    result = report()
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["n"], result["scores"])
