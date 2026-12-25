"""Only Q51 history can fit the Q51b axes. Paired reference centering and cross-fit."""

import sys
from pathlib import Path

import numpy as np
import q51_data as hist
from q48_data import digest, save
from q48_model import load
from q49_model import matrix
from q51_model import schedule
from q51b_model import OLD, factors, fit


def indices(q):
    # Pair by physical name order, with voice held fixed for subject,
    # and subject position held fixed for voice.
    keys = {}
    for j, (_, t, opening, v, last) in enumerate(q):
        keys[t // 2, opening, (t % 2) ^ last, last ^ v, v] = j
    assert len(keys) == 96
    return np.array(
        [
            [
                [j, keys[p, o, r, s ^ int(a == 0), v ^ int(a == 1)]]
                for (p, o, r, s, v), j in keys.items()
                if (s, v)[a] == 0
            ]
            for a in range(2)
        ]
    )


def train_axes(x, p):
    return np.stack([fit(x[index]) for index in p])


def history(root):
    hashes = load(OLD / "blind.json")["blocks"]
    xx = []
    pp = []
    for i in range(hist.N):
        assert digest(root / f"{i}.f32") == hashes[str(i)][0]
        z = matrix(root, i)
        xx.append(z[100:196])
        pp.append(indices(hist.block(i)[-1]) + 96 * i)
    return np.vstack(xx), np.stack(pp, 1)


def run(root, out):
    x, p = history(root)
    rows = []
    for fold in range(6):
        keep = np.arange(hist.N) % 6 != fold
        w = train_axes(x, p[:, keep].reshape(2, -1, 2))
        for i in np.flatnonzero(~keep).tolist():
            z = matrix(root, i)
            _, _, state, ids, y, first, _ = hist.block(i)
            target = {j: ids.index(y[j]) for j in first if state[y[j] // 2] == "yes"}
            old = load(root / f"{i}.blind")
            e = np.array(old["events"])[:100]
            m, _ = factors(z[100:200], z[:100].reshape(5, 20, -1), e, w)
            rec = old["read"]
            row = {}
            for arm, val in {"base": np.array(old["m"]["base"][:100]), **m}.items():
                s = np.where(abs(val) > 1e-10, 2 * e + (val < 0), -1)
                paid = schedule(old["rank"], s, first + list(range(96, 100)), 8)
                ok = [j for j, t in target.items() if s[j] == t]
                row[arm] = [
                    len(ok),
                    sum(
                        j in paid
                        and rec["base" if arm == "base" else "shrink"][s[j]] == s[j]
                        for j in ok
                    ),
                ]
            rows.append(row)
    counts = {a: np.array([r[a] for r in rows]) for a in rows[0]}
    diff = counts["factor"] - counts["base"]
    assert (diff.mean(0) > 0).all() and (
        counts["factor"].sum(0) > counts["direct"].sum(0)
    ).all()
    cov = np.cov(diff.T)
    sim = np.random.default_rng(5151).multivariate_normal([0, 0], cov, 50000)
    power = {}
    for n in [224, 64]:
        power[n] = {
            str(effect): float(
                ((sim + np.sqrt(n) * effect) > 1.96 * np.sqrt(np.diag(cov)))
                .all(1)
                .mean()
            )
            for effect in [0.18, 0.36, 0.54]
        }
    weights = train_axes(x, p.reshape(2, -1, 2))
    np.save(out / "weights.npy", weights)
    save(
        out / "model.json",
        {
            "proposal": "factor",
            "receiver": "shrink",
            "foldTotals": {a: v.sum(0).tolist() for a, v in counts.items()},
            "cov": cov.tolist(),
            "power": power,
            "weights": digest(out / "weights.npy"),
            "history": digest(OLD / "blind.json"),
            "receiverFit": digest(OLD / "model.json"),
        },
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
