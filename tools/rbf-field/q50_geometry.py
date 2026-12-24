"""Independent reference chart and continuous branch. No recalibration at any depth."""

from collections import defaultdict

import numpy as np
from group_bank import training
from q48_math import check_lens, move, share, warp
from q49_audit import OUTCOMES, classify
from q49_geometry import chart
from q50_freeze import EPS, evaluate, vote
from q50_model import H


def transforms(ref, p, q):
    mean = ref.mean(0)
    v = np.linalg.svd(ref - mean, full_matrices=False)[2][:8]
    cut = np.median((ref - mean) @ v.T, 0)

    def bits(a):
        return ((a - mean) @ v.T > cut).astype(float)

    b = bits(ref)

    def std(a):
        return (a - b.mean(0)) / b.std(0)

    _, s, w = np.linalg.svd(std(b), full_matrices=False)

    def plane(a):
        return std(a) @ w[:2].T

    def lift(a):
        t = plane(a) * np.sqrt(len(b)) / np.linalg.norm(s[:2])
        r = (t * t).sum(-1, keepdims=True)
        return np.concatenate([2 * t, 1 - r], -1) / (1 + r)

    out = {
        "native": lambda z: z,
        "mid": lambda z: warp(z, p, np.sqrt(q)),
        "lens": lambda z: warp(z, p, q),
        "plane": lambda z: plane(bits(z)),
        "sphere": lambda z: lift(bits(z)),
    }
    if share(s * s) >= 0.4:

        def phi(a):
            h = plane(a)[:, :1] / plane(b)[:, 0].std() * np.arange(1, 5)
            return np.column_stack([np.ones(len(h)), np.cos(h), np.sin(h)])

        g = phi(b)
        W = np.linalg.solve(g.T @ g + 0.01 * np.eye(9), g.T @ lift(b))
        out["curve"] = lambda z: phi(bits(z)) @ W
    out["coverage"] = lambda z: lift(move(bits(z), lift, lift(np.ones(8)), True)[0])
    out["origin"] = lambda z: lift(move(bits(z), lift, np.array([0.0, 0.0, 1.0]), False)[0])
    return out


def scan(root, ref, panels):
    base = training(root / "group")[0].reshape(-1, 1024)
    ops = transforms(base, ref.pole, ref.Q)
    xs = np.concatenate([x for x, _, _ in panels]).reshape(-1, 2, 8, 1024)
    neutral = np.concatenate([k for _, k, _ in panels]).reshape(-1, 4, 1024)
    out = chart(base, xs, neutral)
    out["scale"] = ref.Q
    results = defaultdict(list)
    errors = []
    norms = []
    corr = []
    ranks = []
    for x, k, r in panels:
        axes = H @ r / 8
        lengths = np.linalg.norm(axes, axis=-1)
        norms.extend(lengths.reshape(-1, 7))
        u = axes / lengths[..., None].clip(EPS)
        corr.extend((u @ u.swapaxes(-1, -2)).reshape(-1, 7, 7))
        ranks.extend(np.linalg.matrix_rank(axes).ravel())
        bank = np.vstack([k.reshape(-1, 1024), r.reshape(-1, 1024)])
        errors.append(check_lens(x, bank, ref.pole, ref.Q))
        for name, fn in ops.items():
            z = fn(np.vstack([x, bank]))
            a, b, c = z[:80], z[80:100].reshape(5, 2, 2, -1), z[100:].reshape(5, 2, 8, -1)
            ev, m, d = evaluate(a, b, c)
            score = (a @ b.reshape(20, -1).T).reshape(80, 5, 4).max(2)
            tied = np.diff(np.sort(score, axis=1)[:, -2:], axis=1).ravel() <= EPS
            pred = np.where(tied, -1, vote(ev, m["gated"]))
            kind, corr0 = classify(pred)
            right = corr0.ravel()
            state = d["signed"]
            sign = np.sign(state[:, :, 1::2] * state[:, :, 2::2])
            if name == "native":
                initial = right
                first = sign
                nativeScore = score
                initialMargin = m["gated"]
            if name == "sphere":
                sphere = right
            previous = sphere if name in ("coverage", "origin", "curve") else initial
            chord = np.linalg.norm(np.diff(a.reshape(5, 2, 8, -1), axis=1), axis=-1)
            results[name].append(
                {
                    "hits": right.sum(),
                    "separatedPairs": (chord > EPS).sum(),
                    "separatedHits": (corr0 * (chord > EPS)).sum(),
                    "separatedSwaps": ((kind == 2) & (chord[:, 0] > EPS)).sum(),
                    "eventTies": tied.sum(),
                    "eventChanges": (ev != nativeScore.argmax(1)).sum(),
                    "signChanges": (sign != first).sum((0, 1)),
                    "undefined": ((state[:, :, 1::2] ** 2 + state[:, :, 2::2] ** 2) <= EPS**2).sum(
                        (0, 1)
                    ),
                    "meanMarginShift": abs(m["gated"] - initialMargin).mean(),
                    "meanChord": chord.mean(),
                    "rescued": (right & ~previous).sum(),
                    "lost": (~right & previous).sum(),
                    **dict(zip(OUTCOMES, np.bincount(kind.ravel(), minlength=6))),
                }
            )
    out["frames"] = {
        name: {
            k: (np.mean if k.startswith("mean") else np.sum)([v[k] for v in rows], axis=0)
            for k in rows[0]
        }
        for name, rows in results.items()
    }
    out["lensResidual"] = max(errors)
    out["minRank"] = min(ranks)
    out["meanAbsCorrelation"] = np.mean(np.abs(corr), axis=0)
    out["minNorm"] = np.min(norms, 0)
    return out
