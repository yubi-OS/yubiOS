"""Matched passive receiver comparisons and a separate voice-routing control."""

import sys
from pathlib import Path

import numpy as np
from q48_data import save
from q48_model import load
from q49_data import bridge
from q49_model import matrix
from q51_model import features, margin, slots
from q51b_data import SPLIT, N, block
from q51b_model import OLD


def route(x, k, nearest, corrected):
    # Use an observable reference voice, independent of the sender and truth.
    scores = x @ k[:, :4].reshape(-1, x.shape[1]).T
    passive = scores[:, 1::2].max(1) > scores[:, ::2].max(1)
    return np.where(passive, corrected, nearest), passive


def archive(root):
    texts, bank, decisions, cases = bridge()
    assert load(root / "bridge.json") == texts
    z = matrix(root, "bridge")
    x = z[288:]
    k = np.concatenate(
        [z[:288].reshape(-1, 4, 1024), matrix(root, "extra").reshape(-1, 16, 1024)], 1
    )
    f = features(x, k, np.load(root / "means.npy"), True)
    spec = load(OLD / "model.json")
    old, new = [slots(f, margin(f, spec["fit"][1], key)) for key in ["base", "shrink"]]
    routed, passive = route(x, k, old, new)
    target = np.array([bank.index(tuple(c["expected"])) for c in cases])
    valid = np.array(
        [
            d["proposals"]["full"] == c["expected"]
            for d, c in zip(decisions, cases, strict=True)
        ]
    )

    def hits(pred):
        ok = pred.reshape(-1, 2) == target[:, None]
        ok[:, 0] &= valid
        return ok.sum(0).tolist()

    return {
        "n": len(cases),
        "passiveChosen": passive.reshape(-1, 2).sum(0).tolist(),
        "base": hits(old),
        "shrink": hits(new),
        "route": hits(routed),
    }


def run(root):
    logs = load(root / "receipts.json")
    result = {"decoder": archive(root)}
    arms = ["base", "uncorrected", "sentence", "shrink", "route"]
    for name, start, stop in [("primary", 0, SPLIT), ("replication", SPLIT, N)]:
        counts = []
        for i in range(start, stop):
            z = matrix(root, i)
            k = z[:100].reshape(5, 20, -1)
            read = load(root / f"{i}.blind")["read"]
            read["route"], _ = route(z[242:252], k, read["base"], read["shrink"])
            _, _, states, ids, *_ = block(i)
            sets = [{u for u, t in enumerate(ids) if states[t // 2] == "yes"}]
            sets.extend(
                {u for _, u, s, _ in logs[i]["primary_" + arm] if s == "yes"}
                for arm in ["base", "new"]
            )
            counts.append(
                [
                    [sum(read[key][u] == u for u in pool) for key in arms]
                    for pool in sets
                ]
            )
        a = np.asarray(counts)
        delta = a[:, :, [1, 3, 3, 4]] - a[:, :, [0, 1, 2, 3]]
        n = len(a)
        rng = np.random.default_rng(510051)
        draws = np.vstack(
            [delta[rng.integers(n, size=(500, n))].sum(1) for _ in range(100)]
        )
        result[name] = {
            "rows": ["allEligible", "baselinePurchases", "newPurchases"],
            "columns": arms,
            "correct": a.sum(0).tolist(),
            "differences": [
                "passive-nearest",
                "shrink-passive",
                "shrink-sentence",
                "route-shrink",
            ],
            "delta": delta.sum(0).tolist(),
            "bounds": np.quantile(draws, [0.025, 0.975], axis=0)
            .transpose(1, 2, 0)
            .tolist(),
        }
    save(root / "receivers.json", result)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
