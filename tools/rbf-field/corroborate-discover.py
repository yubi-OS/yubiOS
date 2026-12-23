"""Fit arbitrary binary response combinations without a supplied grouping or parity function."""

import sys
import importlib
from itertools import product
from math import prod, log2
from functools import lru_cache

q = importlib.import_module("corroborate-links")
PATTERNS = ["".join(x) for x in product("01", repeat=3)]
PRICES = {
    "free": 0,
    "low": 0.025,
    "joint": 0.05,
    "high": 0.1,
    "highest": 0.2,
    "product": 0.05,
}


def estimate(bits, truth):
    counts = [dict.fromkeys(PATTERNS, 1) for _ in range(2)]
    for draw in bits:
        for row, y in zip(draw, truth, strict=True):
            counts[y]["".join(map(str, row))] += 1
    return [{s: n / sum(row.values()) for s, n in row.items()} for row in counts]


def marginalize(table):
    @lru_cache(None)
    def mass(y, h):
        return sum(
            v
            for s, v in table[y].items()
            if all(b == "-" or b == a for a, b in zip(s, h, strict=True))
        )

    return mass


def information(mass, indices):
    value = 0
    for bits in product("01", repeat=len(indices)):
        h = list(q.EMPTY)
        for i, b in zip(indices, bits, strict=True):
            h[i] = b
        p = [mass(y, "".join(h)) for y in [0, 1]]
        value += sum(0.5 * z * log2(2 * z / sum(p)) for z in p)
    return round(value, 7)


def freeze():
    prompts, _ = q.bank("dev")
    truth, _ = q.outcomes("dev", prompts)
    table = estimate(q.generate("dev", truth), truth)
    mass = marginalize(table)

    def independent(y, h):
        return prod(
            mass(y, q.observe(q.EMPTY, i, int(b))) for i, b in enumerate(h) if b != "-"
        )

    fit = {k: q.data.read(q.ROOT / "policy.json")["fit"][k] for k in ["cuts", "prior"]}
    tables = {
        mode: [
            q.solve(
                fit, k, y, "joint", independent if mode == "product" else mass, price
            )
            for k in range(4)
            for y in range(2)
        ]
        for mode, price in PRICES.items()
    }
    info = {
        s: information(mass, list(map(int, s)))
        for s in ["0", "1", "2", "01", "02", "12", "012"]
    }
    return dict(fit=fit, probabilities=table, information=info, tables=tables)


if __name__ == "__main__":
    policy = freeze()
    path = q.ROOT / "discovery-policy.json"
    if sys.argv[1:] == ["save"]:
        q.data.save(path, policy)
    else:
        assert policy == q.data.read(path)
    print(policy["information"])
