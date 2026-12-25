"""Post hoc event-level transition tables. Each supported event can yield zero, one or two ordered returns."""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
from coverage_audit import intervals
from coverage_data import D, N
from q48_data import digest, save
from q48_model import load


def transitions(pairs):
    table = np.zeros((3, 3), int)
    delta = []
    for left, right in pairs:

        def directions(items):
            return Counter(t // 2 for t in set(items))

        a, b = directions(left), directions(right)
        keys = a.keys() | b.keys()
        assert len(keys) <= 3
        for j in keys:
            table[a[j], b[j]] += 1
        table[0, 0] += 3 - len(keys)
        delta.append(
            [len(b) - len(a), sum(v == 2 for v in b.values()) - sum(v == 2 for v in a.values())]
        )

    def totals(counts):
        return {
            "reached": int(counts[1] + counts[2]),
            "both": int(counts[2]),
            "distinct": int(counts[1] + 2 * counts[2]),
        }

    z = np.array(delta)
    ix = np.random.default_rng(51050).integers(len(z), size=(50000, len(z)))
    return {
        "table": table.tolist(),
        "baseline": totals(table.sum(1)),
        "comparison": totals(table.sum(0)),
        "changePerFamily": {
            k: intervals(a, ix)
            for k, a in zip(
                ("reached", "both", "distinct"), (z[:, 0], z[:, 1], z.sum(1)), strict=True
            )
        },
    }


def run(root):
    history = load(D / "history.json")
    prior = transitions(
        [(b["value_local"], b["transport_candidate"]) for b in history["orderedIDs"]]
    )
    out = {"historical": prior}
    results = load(D / "results.json")
    for panel in ("former", "names"):
        path = root / (panel + "-receipts.json")
        assert digest(path) == results[panel]["receipts"]
        data = load(path)
        assert len(data) == N

        def good(row, arm):
            return [t for _, t, status, _, _, ok in row[arm] if status == "yes" and ok]

        for arm in ("q50", "factorialRoundRobin"):
            counts = transitions([(good(row, "baseline"), good(row, arm)) for row in data])
            for name, key in (("baseline", "baseline"), ("comparison", arm)):
                for field in ("both", "distinct"):
                    assert counts[name][field] == results[panel]["policies"][key][field]
            out[panel + "_" + arm] = counts
    return out


if __name__ == "__main__":
    save(D / "reach.json", run(Path(sys.argv[1])))
