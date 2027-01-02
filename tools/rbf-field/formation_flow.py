"""Linear response and one-shot source interventions in the transformed clock."""

import numpy as np
from scipy.special import softmax
from scipy.linalg import eigh
from formation import ROOT, f, r, data, chart


def weights(R, X, s):
    return softmax(s * (X @ R.T), axis=1)


def jvp(R, W, V, s):
    A = V @ R.T
    return s * ((A - (A * W).sum(1, keepdims=True)) * W) @ R - V


def path(R, X, grid):
    y = X.copy()
    states = []
    for s, t in zip(grid, grid[1:]):
        w = weights(R, y, s)
        states.append((w, s, 1 - s / t))
        y = y + (1 - s / t) * (w @ R - y)
    return states, weights(R, y, grid[-1])


def contrast(R, w, H):
    # Signed gradient of the (unscaled) log odds of the two leading families.
    a, b = np.argsort(-(w @ H), axis=1, kind="stable")[:, :2].T

    def mean(idx):
        p = w * H.T[idx]
        return (p / p.sum(1, keepdims=True)) @ R

    return mean(a) - mean(b)


def window(R, states, w, H):
    # Backpropagate the terminal log odds through every discrete update.
    v = contrast(R, w, H)
    norms = []
    for p, s, h in reversed(states):
        v = v + h * jvp(R, p, v, s)
        norms.append(np.linalg.norm(v, axis=1))
    return np.array(norms[::-1]).argmax(0)


def advance(R, states, V):
    for w, s, h in states:
        V = V + h * jvp(R, w, V, s)
    return V


def top(R, G, w):
    # Leading eigenvector via the weighted centered Gram matrix.
    m = G @ w
    D = np.sqrt(w)
    A = D[:, None] * (G - m[:, None] - m[None, :] + w @ m) * D[None, :]
    v, U = eigh(A, subset_by_index=[len(w) - 1] * 2, check_finite=False)
    z = U[:, 0] * D
    return v[0], (z - z.sum() * w) @ R / np.sqrt(v[0])


def stability(R, X, H, grid):
    rng = np.random.default_rng(4303)
    G = R @ R.T
    states, _ = path(R, X, grid)
    out = []
    for j in (0, 6, 12, 18, 23):
        W, s, h = states[j]
        values, vecs = zip(*(top(R, G, w) for w in W))
        U = np.array(vecs)
        assert np.allclose(np.linalg.norm(U, axis=1), 1, atol=1e-5)
        rates = s * np.array(values) - 1
        assert np.allclose(jvp(R, W, U, s), rates[:, None] * U, atol=1e-6)
        record = dict(index=j, precision=float(s), positive=int(sum(rates > 0)))
        for k, V in [
            ("leading", U),
            ("contrast", r.unit(contrast(R, W, H))),
            ("random", r.unit(rng.normal(size=X.shape))),
        ]:
            gain = (V * jvp(R, W, V, s)).sum(1)
            proj = V @ R.T
            centered = proj - (W * proj).sum(1, keepdims=True)
            total = (W * centered**2).sum(1)
            between = (((W * centered) @ H) ** 2 / (W @ H)).sum(1)
            assert np.all(between <= total + 1e-10)
            future = advance(R, states[j:], V)
            amp = np.linalg.norm(future, axis=1)
            leak = 1 - ((future * V).sum(1) / amp) ** 2
            record[k] = dict(
                rate=float(np.median(gain)),
                share=float(between.sum() / total.sum()),
                medianAmp=float(np.median(amp)),
                amplified=int(sum(amp > 1)),
                offAxis=float(np.median(leak)),
            )
        out.append(record)
    return out


def graph(R, X, H):
    from scipy.spatial.distance import pdist

    rng = np.random.default_rng(4304)
    gamma = 0.5 / np.median(pdist(R, "sqeuclidean"))
    K = np.exp(-gamma * (2 - 2 * R @ R.T))
    d = K.sum(1) ** 0.5
    U = np.linalg.eigh(K / np.outer(d, d))[1][:, -9:-1]
    W = softmax(2 * gamma * (X @ R.T), axis=1)
    C = H / H.sum(0)
    base = W @ C
    part = ((W / d) @ U) @ (U.T @ (d[:, None] * C))
    rest = base - part
    assert np.allclose(rest + part, base)
    hit = lambda z: int(sum(z.argmax(1) == truth()))
    # Permuting the removed block across held-out rows preserves every singular value.
    null = np.array([hit(base - part[rng.permutation(len(X))]) for _ in range(999)])
    return dict(
        full=hit(base),
        removed=hit(rest),
        restored=hit(rest + part),
        randomMean=float(null.mean()),
        random95=np.percentile(null, [2.5, 97.5]).tolist(),
        p=float((1 + sum(null <= hit(rest))) / 1000),
    )


def edits(R, X, H):
    center = R.mean(0)
    V = np.linalg.svd(R - center, full_matrices=False)[2][:2]
    # Reflect across each reference median, holding the competing classes fixed.
    d = 2 * (np.median(R @ V.T, axis=0) - X @ V.T)
    a, b = [d[:, j, None] * V[j] for j in range(2)]
    assert np.allclose((X + a) + b, (X + b) + a)
    i, k = np.argsort(-(weights(R, X, 32) @ H), axis=1)[:, :2].T

    def score(z):
        p = np.log(weights(R, z, 32) @ H)
        return p[np.arange(len(z)), i] - p[np.arange(len(z)), k]

    y, u, v, t = map(score, [X, X + a, X + b, X + a + b])
    return dict(
        medianAbsoluteInteraction=float(np.median(abs(t - u - v + y))),
        jointOnly=int(sum((u >= 0) & (v >= 0) & (t < 0))),
        additiveSignMiss=int(sum((t < 0) != ((u + v - y) < 0))),
    )


def truth():
    return np.array([f.families.index(f.rows[i]["family"]) for i in f.held])


def measure(R, X, H, U, grid, diag):
    states, w = path(R, X, grid)
    time = window(R, states, w, H)
    n = len(X)

    def votes(donor, j, g=grid):
        z = X @ R.T
        A = 0.05 * (donor @ R.T)
        G = R @ R.T
        for i, (s, t) in enumerate(zip(g, g[1:])):
            z += A * np.broadcast_to(i == j, (n,))[:, None]
            z += (1 - s / t) * (softmax(s * z, axis=1) @ G - z)
        return (softmax(g[-1] * z, axis=1) @ H).argmax(1)

    mid = len(states) // 2
    rng = np.random.default_rng(4305)
    base = (w @ H).argmax(1)
    direct = (weights(R, X, grid[-1]) @ H).argmax(1)
    assert np.array_equal(votes(U, -1), base)
    fine = np.geomspace(grid[0], grid[-1], 49)
    alt, w2 = path(R, X, fine)
    refined = window(R, alt, w2, H)
    choices = dict(
        base=base,
        direct=direct,
        mid=votes(U, mid),
        soft=votes(U, diag["soft"]),
        drop=votes(U, diag["drop"]),
        predicted=votes(U, time),
        shift=votes(np.roll(U, 1, 0), time),
        isotropic=votes(r.unit(rng.normal(size=X.shape)), time),
        fixed48=votes(U, 2 * time, fine),
        predicted48=votes(U, refined, fine),
    )
    every = np.stack([votes(U, i) for i in range(24)])
    assert np.array_equal(every[time, np.arange(n)], choices["predicted"])
    return dict(
        time=time.tolist(),
        refined=refined.tolist(),
        every=every.tolist(),
        choices={k: z.tolist() for k, z in choices.items()},
    )


def forecast():
    config = data.read(ROOT / "pilot/refine.json")
    R = f.c.unit(f.x[f.ref])
    lift, ratio = chart(R)
    results = {}
    for name, T, rho in [("native", lambda x: x, 1.0), ("matched", lift, ratio)]:
        results[name] = {}
        grid = np.geomspace(4, 256, 25) * rho
        for k in ("D", "E"):
            results[name][k] = measure(
                T(R),
                T(f.sources[k]),
                f.hot,
                T(f.sources["source"]),
                grid,
                config[name]["diag"],
            )
    data.save(ROOT / "windows.json", results)


def score():
    result = {}
    for name, paths in data.read(ROOT / "windows.json").items():
        result[name] = {}
        for k, row in paths.items():
            hit = {a: np.array(b) == truth() for a, b in row["choices"].items()}
            c = hit["predicted"]
            avg = (np.array(row["every"]) == truth()).mean(0)
            draw = np.random.default_rng(4306).integers(len(c), size=(9999, len(c)))
            interval = lambda b: np.percentile(
                (c - b.astype(float))[draw].sum(1), [2.5, 97.5]
            ).tolist()
            result[name][k] = dict(
                hits={a: int(sum(b)) for a, b in hit.items()},
                uniform=float(avg.sum()),
                vsRandom95=interval(avg),
                vsDirect95=interval(hit["direct"]),
                repaired=int(sum(c & ~hit["base"])),
                harmed=int(sum(~c & hit["base"])),
                timings=np.bincount(row["time"], minlength=24).tolist(),
            )
    data.save(ROOT / "timing.json", result)
    print(result)


def spectrum():
    R = f.c.unit(f.x[f.ref])
    lens, scale = chart(R)
    result = {}
    for mode, T, rho in [("native", lambda x: x, 1.0), ("matched", lens, scale)]:
        A, X = T(R), T(f.sources["source"])
        result[mode] = dict(
            rates=stability(A, X, f.hot, np.geomspace(4, 256, 25) * rho),
            graph=graph(A, X, f.hot),
            edits=edits(A, X, f.hot),
        )
        print(mode, result[mode]["graph"], result[mode]["edits"], flush=True)
    data.save(ROOT / "spectrum.json", result)


if __name__ == "__main__":
    import sys

    dict(spectrum=spectrum, forecast=forecast, score=score)[sys.argv[1]]()
