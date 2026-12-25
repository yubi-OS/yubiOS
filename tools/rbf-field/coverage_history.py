"""Historical recount from rendered strings, raw vectors and source receipts, without Q50 votes or delivery tables."""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
from q48_data import digest, save
from q48_model import load
from q50_data import D, N, block


def recount(root):
    lock = load(D / "frozen.json")
    assert digest(root / "receipts.json") == load(D / "diagnostics.json")["receipts"]
    assert digest(root / "queues.json") == lock["frozen"]["queues.json"]
    receipts = load(root / "receipts.json")
    plans = load(root / "queues.json")
    rows = []
    ordered = []
    for i in range(N):
        path = root / f"{i}.f32"
        assert digest(path) == lock["inputs"][str(i)]
        raw = np.fromfile(path, "<f4").reshape(390, 1024).astype(float)
        z = raw / np.linalg.norm(raw, axis=1, keepdims=True)
        texts, events, states, ids = block(i)
        candidates = z[:100].reshape(5, 20, -1)[:, :4].reshape(20, -1)
        decoded = {}
        for t in ids:
            a, v, b = events[t]
            y = z[texts.index(f"Report — {b} was {v} by {a}.")]
            decoded[t] = ids[np.linalg.norm(candidates - y, axis=1).argmin() // 2]
        block_record = {}
        ordered.append({})
        for policy in ("value", "transport"):
            queue = plans[i]["queues"][policy]
            for assignment in ("local", "candidate"):
                choices = plans[i][assignment]
                verified = []
                correct = []
                for j in queue:
                    t = ids[choices[j]]
                    if j < 96 and j // 8 == t and states[t // 2] == "yes":
                        verified.append((j, int(t)))
                        if decoded[t] == t:
                            correct.append(tuple(events[t]))
                if (policy == "value") == (assignment == "local"):
                    receipt = [
                        (j, t) for j, t, status, *_ in receipts[i][policy] if status == "yes"
                    ]
                    assert verified == receipt
                ordered[-1][policy + "_" + assignment] = sorted({events.index(t) for t in correct})
                block_record[policy + "_" + assignment] = [
                    len(verified),
                    len({t for _, t in verified}),
                    len(correct),
                    len(set(correct)),
                ]
        rows.append(block_record)
    totals = {k: np.sum([row[k] for row in rows], axis=0).tolist() for k in rows[0]}
    delta = Counter(z["transport_candidate"][3] - z["value_local"][3] for z in rows)
    return {
        "columns": ["positive", "uniquePositive", "correct", "uniqueCorrect"],
        "totals": totals,
        "histogram": dict(delta),
        "byBlock": rows,
        "orderedIDs": ordered,
    }


if __name__ == "__main__":
    r = recount(Path(sys.argv[1]))
    print(r["totals"], r["histogram"])
    save(Path(sys.argv[2]), r)
