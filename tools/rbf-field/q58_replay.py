"""Replay sealed Q58 end to end using private cached CLS batches and Q56 weights."""

import json
import sys
from pathlib import Path

import q58_audit
import q58_blind
import q58_cache
import q58_challenge
import q58_history
import q58_measure
from q53_data import save, sha
from q58_data import D


def check(root, *names):
    for name in names:
        path = name + ".json"
        if sha(root / path) != sha(D / path):
            raise ValueError(f"drift in {name}")
        print("Matched", path)


def replay(weights, root):
    q58_cache.prepare(weights, root)
    check(root, "design", "lists")
    q58_cache.rank(weights, root)
    check(root, "rank")
    q58_blind.blind(weights, root)
    check(root, "seal", "reread-plan")
    q58_measure.measure(weights, root)
    check(root, "test-probes", "replica-probes", "results")
    with (root / "challenge.jsonl").open("w", encoding="utf-8") as out:
        data = q58_challenge.report(out)
    (root / "challenge.json").write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    q58_audit.audit(root)
    save(root / "history.json", q58_history.audit(root))
    check(root, "challenge", "audit", "history")
    print("All 11 Q58 comparisons matched.")


if __name__ == "__main__":
    replay(*map(Path, sys.argv[1:]))
