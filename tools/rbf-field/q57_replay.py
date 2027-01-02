"""Offline replay of Q57 from private precomputed Cloudflare batches."""

import sys
from pathlib import Path

import q57_bridge
import q57_cache
import q57_clock
import q57_compare
import q57_decide
import q57_ledger_bench
import q57_run
import q57_runtime
from q53_data import load, save, sha
from q57_data import D


def supplement(root):
    save(root / "calibration.json", load(root / "fit.json")["settings"])
    save(root / "compare.json", q57_compare.compare(root))
    save(root / "bridge.json", q57_bridge.run(root))
    save(root / "clock.json", q57_clock.run(root))
    changes = {}
    for wave in q57_decide.WAVES:
        rows = load(root / (wave + "-trace.json"))
        changes[wave] = [r for r in rows if r["gain"] != r["q56"]]
    save(root / "switches.json", changes)
    save(
        root / "trace-hashes.json",
        {f.name: sha(f) for f in sorted(root.glob("*-trace.json"))},
    )


def check(root, *names):
    for name in names:
        if sha(root / name) != sha(D / name):
            raise ValueError("replay mismatch " + name)
        print("Matched", name)


def replay(weights, root):
    q57_cache.prepare(weights, root)
    check(root, "design.json", "lists.json")
    q57_cache.rank(weights, root)
    check(root, "rank.json")
    q57_decide.decide(root)
    check(root, "seal.json")
    q57_cache.expand_rank(weights, root)
    with (root / "ledger.jsonl").open("w") as log:
        save(root / "ledger.json", q57_ledger_bench.report(log))
    q57_run.run(root)
    q57_run.regenerate(root, weights)
    q57_runtime.replay(weights, root)
    supplement(root)
    reports = sorted(
        p.name
        for p in D.glob("*.json")
        if p.name
        not in (
            "protocol.json",
            "pilot-review.json",
            "design.json",
            "lists.json",
            "rank.json",
            "seal.json",
        )
    )
    check(root, *reports)
    print("All", 4 + len(reports), "archived checks matched.")


if __name__ == "__main__":
    replay(*map(Path, sys.argv[1:]))
