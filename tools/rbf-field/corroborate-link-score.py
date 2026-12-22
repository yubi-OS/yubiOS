"""Replay the Q42 decision tables with simulated independent sources."""

import importlib
import sys
from collections import Counter

import numpy as np

q = importlib.import_module("corroborate-links")


def score(policy, split, prices=None):
    prompts, prior = q.bank(split)
    y, verbs = q.outcomes(split, prompts)
    records = q.generate(split, y)
    shifted = records.copy()
    shifted[:, :, 2] = np.roll(records[:, :, 2], 1, axis=1)
    out = dict(n=len(y), repeats=q.N, arms={}, ledger=[])
    for mode in (q.MODES if prices is None else prices):
        price = q.PRICE if prices is None else prices[mode]
        counts = Counter()
        source = shifted if mode == "shift" else records
        for rep, draw in enumerate(source):
            for i, obs in enumerate(draw):
                row = q.run(policy, prior[i], mode, obs.__getitem__)
                a, v, b = row["proposal"]
                paid = dict(row["paid"])
                conf = row["confidence"]
                assert len(paid) == len(row["paid"]) and v == prior[i][0][1]
                ok = (a > b) == int(y[i])
                exact = ok and v == verbs[i]
                x, _, z = prior[i][0]
                old = ((x > z) == int(y[i])) and v == verbs[i]
                counts.update(
                    dict(
                        checks=len(paid),
                        role=ok,
                        exact=exact,
                        repairs=exact and not old,
                        harms=old and not exact,
                        confidence=conf,
                        exclusions=conf >= 0.95,
                        falseExclusions=conf >= 0.95 and not ok,
                        conflicts=len(paid) == 3 and paid[0] != (paid[1] ^ paid[2]),
                        linked=1 in paid and 2 in paid,
                        witness=0 in paid,
                    )
                )
                if mode == "joint" and rep == 0:
                    out["ledger"].append(row)
        counts["utility"] = counts["exact"] - price * counts["checks"]
        counts["roleUtility"] = counts["role"] - price * counts["checks"]
        counts["confidence"] /= len(y)
        out["arms"][mode] = {k: round(v / q.N, 7) for k, v in counts.items()}
    return out


def main():
    policy = q.data.read(q.ROOT / "policy.json")
    result = {split: score(policy, split) for split in ["test", "transfer", "q40"]}
    result["pass"] = all(
        result[s]["arms"]["joint"][k] > result[s]["arms"]["greedy"][k]
        for s in ("test", "transfer")
        for k in ("utility", "exact")
    )
    file = q.ROOT / "links.json"
    if sys.argv[1:] == ["save"]:
        q.data.save(file, result)
    else:
        assert result == q.data.read(file)
    for split in ("test", "transfer", "q40"):
        print(split)
        for k, z in result[split]["arms"].items():
            print(
                k,
                *[
                    z[x]
                    for x in [
                        "exact",
                        "role",
                        "checks",
                        "utility",
                        "repairs",
                        "harms",
                        "conflicts",
                        "exclusions",
                        "falseExclusions",
                        "confidence",
                    ]
                ]
            )


if __name__ == "__main__":
    main()
