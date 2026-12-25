"""Recount the historical numerator, denominator and losses from source receipts and bare vectors."""

import sys
from pathlib import Path

import numpy as np
from coverage_data import D, block
from q48_data import digest, save
from q48_model import load


def recount(root):
    f = root / "former-receipts.json"
    assert digest(f) == load(D / "results.json")["former"]["receipts"]
    h = load(D / "blind.json")["vectors"]
    rows = []
    for i, queues in enumerate(load(f)):
        path = root / f"{i}.f32"
        assert digest(path) == h[str(i)]
        data = np.fromfile(path, "<f4").reshape(306, 1024).astype(float)
        x = data / np.linalg.norm(data, axis=1, keepdims=True)
        text, events, states, ids, y = block(i)
        k = x[:100].reshape(5, 20, -1)[:, :4].reshape(20, -1)
        eligible = {t for t in ids if states[t // 2] == "yes"}
        readable = set()
        for t in eligible:
            a, v, b = events[t]
            z = x[text.index(f"Report — {b} was {v} by {a}.")]
            if ids[np.linalg.norm(k - z, axis=1).argmin() // 2] == t:
                readable.add(t)
        bought = []
        for j, t, status, packet, size, correct in queues["factorialRoundRobin"]:
            assert (status == "yes") == bool(y[j] == t and t in eligible)
            if status == "yes":
                assert packet and size
                bought.append(t)
            assert correct == bool(status == "yes" and t in readable)
        assert len(eligible) == 6 and len(queues["factorialRoundRobin"]) == 50
        rows.append(
            [
                len(eligible),
                len(readable),
                len(set(bought)),
                len(readable.intersection(bought)),
                sum(t in readable for t in bought),
            ]
        )
    return {
        "metrics": ["eligible", "readable", "verified", "delivered", "includingRepeats"],
        "totals": np.sum(rows, axis=0).tolist(),
        "blocks": rows,
    }


if __name__ == "__main__":
    d = recount(Path(sys.argv[1]))
    print(d["totals"])
    save(Path(sys.argv[2]), d)
