"""Grouped historical calibration. Never reads Q51 queries."""

import json
import sys
from pathlib import Path

import numpy as np
from coverage_data import block as first
from q48_data import digest, save
from q49_model import matrix
from q51_model import ARMS, D, features, fit, margin, schedule, slots
from readback_audit import pools
from readback_data import block as second


def history(old, new):
    for src, root, n, fn in [
        ("coverage", old, 52, first),
        ("readback", new, 50, second),
    ]:
        blind = json.loads((D.parent / src / "blind.json").read_text())
        assert digest(root / "plans.json") == blind["plans"]
        plans = json.loads((root / "plans.json").read_text())
        for i in range(n):
            assert digest(root / f"{i}.f32") == blind["vectors"][str(i)]
            text, _events, states, ids, y = fn(i)
            plan = plans[i]["former" if src == "coverage" else "plan"]
            target = np.array(
                [
                    list(ids).index(t) if t >= 0 and states[t // 2] == "yes" else -1
                    for t in y
                ]
            )
            pairs = {}
            for j in np.flatnonzero(target >= 0):
                key = (
                    target[j] // 2,
                    text[100 + j].split(" met,")[0],
                    " was " in text[100 + j],
                )
                pairs.setdefault(key, [None, None])[target[j] % 2] = j
            p = np.array(list(pairs.values()))
            r = np.array(
                [[j, j + 1] for j in range(0, 10, 2) if states[ids[j] // 2] == "yes"]
            )
            pool = next(pools(y, i + (1000 if src == "coverage" else 0)))[1][0]
            assert p.shape == (24, 2) and r.shape == (3, 2)
            yield (
                matrix(root, i)[:210],
                (p, r),
                target,
                pool,
                np.argsort(plan["order"]["value"]),
                plan,
            )


def train(old, new, means):
    rows = []
    for z, pairs, t, pool, rank, plan in history(old, new):
        k = z[:100].reshape(5, 20, -1)
        f = features(z[100:200], k, means)
        r = features(z[200:], k, means, True)
        assert slots(f, f["base"]).tolist() == plan["slots"]["nearest"]
        rows.append(((f, r), pairs, t, pool, rank))

    def model(index, stage):
        return fit(
            *[
                np.concatenate(
                    [rows[i][0][stage][key][rows[i][1][stage]] for i in index]
                )
                for key in ("m", "f")
            ]
        )

    index = np.arange(len(rows))
    names = list(ARMS)
    scores = np.zeros((len(rows), len(names), len(names), 2), int)
    stats = np.zeros((2, len(names), 3))
    for fold in range(6):
        idx = index[index % 6 != fold]
        for j in index[index % 6 == fold]:
            feats, pairs, t, pool, rank = rows[j]
            pred = []
            for stage in range(2):
                ft = feats[stage]
                weights = model(idx, stage)
                v = []
                for a, name in enumerate(names):
                    m = margin(ft, weights, name)
                    u = m[pairs[stage]]
                    stats[stage, a] += [
                        (u[:, 0] > u[:, 1]).sum(),
                        (u.mean(1) ** 2).sum(),
                        len(u),
                    ]
                    v.append(slots(ft, m))
                pred.append(v)
            for a, s in enumerate(pred[0]):
                paid = schedule(rank, s, pool, 8)
                ok = [j for j in paid if s[j] == t[j]]
                scores[j, a, :, 0] = np.sum((s[pool] == t[pool]) & (t[pool] >= 0))
                scores[j, a, :, 1] = [sum(r[s[h]] == s[h] for h in ok) for r in pred[1]]
    total = scores.sum(0)
    # Select non-null corrections among candidates retaining signed separation.
    candidates = [j for j, n in enumerate(names) if n not in ("base", "shuffle")]

    def allowed(stage, a):
        return stats[stage, a, 0] >= stats[stage, 0, 0] - 0.01 * stats[stage, 0, 2]

    a, b = max(
        (
            (a, b)
            for a in candidates
            for b in candidates
            if allowed(0, a) and allowed(1, b)
        ),
        key=lambda ab: (
            total[ab][1],
            total[ab][0],
            -sum(len(ARMS[names[i]]) for i in ab),
            -sum(ab),
        ),
    )
    delta = scores[:, a, b] - scores[:, 0, 0]
    sd = delta.std(0, ddof=1)
    n = max(224, int(np.ceil((3.242 * sd.max() / 0.18) ** 2)))
    rng = np.random.default_rng(51051)
    noise = rng.multivariate_normal([0, 0], np.cov(delta.T), size=50000)

    def power(n):
        return float(np.mean((noise + 0.18 * np.sqrt(n) > 1.96 * sd).all(1)))

    while power(n) < 0.90:
        n += 1
    return {
        "arms": names,
        "proposal": names[a],
        "receiver": names[b],
        "folds": 6,
        "counts": total.tolist(),
        "stats": stats.tolist(),
        "sd": sd.tolist(),
        "N": n,
        "jointPower": power(n),
        "fit": [model(index, i) for i in range(2)],
    }


if __name__ == "__main__":
    old, new, root = map(Path, sys.argv[1:])
    data = train(old, new, np.load(root / "means.npy"))
    save(root / "model.json", data)
    print({k: v for k, v in data.items() if k not in ("fit", "counts", "stats")})
    for arm, counts, s in zip(data["arms"], data["counts"], data["stats"][0]):
        print(arm, counts[0], max(c[1] for c in counts), s[:2])
