"""Exploratory reduced-pool simulations on the sealed scores. No model fitting or new receipts."""

import sys
from pathlib import Path

import numpy as np
from coverage_audit import intervals
from coverage_data import D, N, block
from q48_data import digest, save
from q48_model import load

# (schedule, direction, take one per predicted slot before repeats)
METHODS = {
    "baseline": ("value", "native", False),
    "q50": ("transport", "gated", False),
    "nearest": ("value", "nearest", False),
    "balanced": ("value", "nearest", True),
    "gatedBalanced": ("transport", "gated", True),
}
R = 256


def order_pool(pools, rank, slot, balance):
    # Only the surviving row indices, frozen ranks and predictions are available here.
    m = pools.shape[1]
    p = np.take_along_axis(pools, rank[pools].argsort(axis=1), 1)
    if balance:
        lookup = np.zeros((len(pools), 10), dtype=int)
        depth = np.empty_like(p)
        for j in range(m):
            idx = np.arange(len(p)), slot[p[:, j]]
            depth[:, j] = lookup[idx]
            lookup[idx] += 1
        p = np.take_along_axis(p, depth.argsort(axis=1, kind="stable"), 1)
    return p[:, : m // 2]


def count(chosen, slot, target, readable):
    proposals = slot[chosen]
    good = (proposals == target[chosen]) & readable[proposals]
    unique = np.zeros((len(chosen), 11), bool)
    unique[np.arange(len(chosen))[:, None], np.where(good, proposals, 10)] = True
    return np.array([unique[:, :10].sum(1).mean(), good.sum(1).mean()])


def pools(i, truth):
    # Counterfactual evaluator creates the pools, then forgets the true labels.
    rng = np.random.default_rng(92000 + i)
    by_direction = np.argsort(truth[:96], kind="stable").reshape(12, 8)
    indices = by_direction[np.arange(12)[None, :, None], rng.uniform(size=(R, 12, 8)).argsort(2)]
    keep = 2 * np.arange(6) + rng.integers(2, size=(R, 6))
    single = indices[np.arange(R)[:, None], keep]
    for label, idx in (("both", indices), ("one", single)):
        for r in (1, 2, 4, 8):
            yield (
                label + str(r),
                np.column_stack(
                    [idx[:, :, :r].reshape(R, -1), np.tile(np.arange(96, 100), (R, 1))]
                ),
            )


def simulate(root):
    assert digest(root / "plans.json") == load(D / "blind.json")["plans"]
    full = load(D / "results.json")
    plans = load(root / "plans.json")
    draws = np.random.default_rng(51050).integers(N, size=(50000, N))
    out = {}
    for panel in ("former", "names"):
        records = {}
        for i, entry in enumerate(plans):
            _, _, states, ids, truth = block(i)
            target = np.array(
                [list(ids).index(t) if t in ids and states[t // 2] == "yes" else -1 for t in truth]
            )
            readable = np.array(entry["receiver"]) == np.arange(10)
            data = entry[panel]
            for tag, pool in pools(i, truth):
                values = records.setdefault(tag, [])
                result = {}
                for method, (schedule, role, balance) in METHODS.items():
                    slot = np.array(data["slots"][role])
                    rank = np.argsort(data["order"][schedule])
                    sel = order_pool(pool, rank, slot, balance)
                    result[method] = count(sel, slot, target, readable)
                    if tag == "both8" and balance:
                        key = "balancedNearest" if role == "nearest" else "balancedQ50"
                        assert np.all(sel == np.array(data["order"][key][:50]))
                values.append(result)
        out[panel] = {}
        for tag, values in records.items():
            by = {key: np.array([a[key] for a in values]) for key in METHODS}
            stats = {}
            for k, z in by.items():
                if tag == "both8":
                    arm = {
                        "balanced": "factorialRoundRobin",
                        "nearest": "factorial",
                        "gatedBalanced": "gatedRoundRobin",
                    }.get(k, k)
                    full_counts = full[panel]["policies"][arm]
                    assert list(z.sum(0)) == [full_counts["distinct"], full_counts["total"]]
                stats[k] = {
                    "mean": z.mean(0).tolist(),
                    "vsBaseline": [intervals(delta, draws) for delta in (z - by["baseline"]).T],
                }
            out[panel][tag] = stats
    return {"drawsPerFamily": R, "metrics": ["distinct", "total"], "panels": out}


if __name__ == "__main__":
    result = simulate(Path(sys.argv[1]))
    save(D / "sparse.json", result)
    for p, v in result["panels"].items():
        for tag, z in v.items():
            print(
                p,
                tag,
                *(k + str(np.round(z[k]["mean"], 3).tolist()) for k in z),
                np.round(z["balanced"]["vsBaseline"][0], 3),
                np.round(z["q50"]["vsBaseline"][0], 3),
            )
