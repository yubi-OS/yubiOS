"""Corrections from the SSM audit, with finite, reproducible counterexamples."""
import numpy as np
from collections import Counter
from scipy.linalg import hadamard
from group_math import unit
from phase_reader import reciprocal
from q48_model import factor


def share(spectrum):
    a = np.sort(np.asarray(spectrum, float))[::-1]
    if a.ndim != 1 or not len(a) or not np.isfinite(a).all() or a.min() < 0:
        raise ValueError("nonnegative spectrum")
    if not a.sum():
        raise ValueError("zero trace")
    ratio = a[:2].sum()/a.sum()
    assert ratio >= min(1, 2/np.count_nonzero(a))-1e-12
    return ratio


def move(rows, lift, target, missing_only=True):
    # Identity is first, including on equal distances or a full coverage row.
    if not np.isin(rows, [0, 1]).all():
        raise ValueError("binary rows required")
    trials = np.stack([rows, *[abs(rows-v) for v in np.eye(rows.shape[1])]], 1)
    d = np.linalg.norm(lift(trials)-target, axis=-1)
    if missing_only:
        d[:, 1:] = np.where(rows == 1, np.inf, d[:, 1:])
    idx = d.argmin(1)
    return trials[np.arange(len(rows)), idx], d[:, 0]-d.min(1)


def counterexamples():
    x = np.array([[i, j, k]+[1]*6 for i, j in [(1, 0), (0, 1), (0, 0)]
                  for k in (1, 1, 0)])
    m = x.mean(0)
    _, _, v = np.linalg.svd(x-m, full_matrices=False)
    def lift(z):
        y = (z-m) @ v[:2].T
        t = (y*y).sum(-1, keepdims=True)
        return np.concatenate([2*y, 1-t], -1)/(1+t)
    row = (m >= .5).astype(float)
    pole = lift(np.ones(9))
    d = np.linalg.norm(lift(row+np.eye(9)[:2])-pole, axis=1)
    chosen, gain = move(row[None], lift, pole)
    assert np.array_equal(chosen[0], row) and gain[0] == 0 and min(d) > 1
    C = np.kron(np.eye(2), [[1., .1], [.1, 1.]])
    T = np.column_stack([np.eye(4), np.array([1, -1, 0, 0])/np.sqrt(1.8)])
    spectra = [share(np.linalg.eigvalsh(u).clip(0)) for u in (C, T.T@C@T)]
    np.testing.assert_allclose(spectra, [.55, .60])
    return dict(forcedChord=d, initial=float(np.linalg.norm(lift(row)-pole)),
                safeGain=gain[0], shares=spectra, halfBitMass=2**(-.5))


def ladder(b):
    counts = [1]+[len(np.unique(b[:, :n], axis=0)) for n in range(1, b.shape[1]+1)]
    delta = np.diff(np.log2(counts))
    assert ((delta >= 0) & (delta <= 1+1e-12)).all()
    return counts, int(np.cumprod(delta >= .5).sum())


def nulls(b):
    counts, n = ladder(b)
    report = {}
    for kind, source in [("full", b), ("prefix", b[:, :n])]:
        chains, depth = [], []
        for seed in range(4):
            rng = np.random.default_rng(48120+seed)
            f = source.copy()
            cells = []
            for step in range(40):
                for i, j in rng.integers(len(f), size=(192, 2)):
                    diff = np.flatnonzero(f[i] != f[j])
                    f[i, diff] = rng.permutation(f[i, diff])
                    f[j, diff] = 1-f[i, diff]
                for axis in (0, 1):
                    np.testing.assert_array_equal(f.sum(axis), source.sum(axis))
                if step >= 8:
                    sizes, selected = ladder(f)
                    cells.append(sizes[n])
                    depth.append(selected)
            chains.append(cells)
        a = np.array(chains)
        report[kind] = dict(average=a.mean(), sd=a.std(), means=a.mean(1),
                            depth=dict(Counter(depth)))
    return dict(ladder=counts, focus=n, samples=report)


def charts(ref, x):
    m = ref.mean(0)
    _, s, v = np.linalg.svd(ref-m, full_matrices=False)
    cut = np.median((ref-m)@v[:8].T, 0)
    def bits(a):
        return ((a-m)@v[:8].T > cut).astype(float)
    b, q = bits(ref), bits(x)
    def standardized(y):
        return (y-b.mean(0))/b.std(0)
    _, values, w = np.linalg.svd(standardized(b), full_matrices=False)
    scale = np.linalg.norm(values[:2])/np.sqrt(len(b))
    def plane(a):
        return standardized(a) @ w[:2].T
    def sphere(a):
        z = plane(a)/scale
        t = (z*z).sum(-1, keepdims=True)
        return np.concatenate([2*z, 1-t], -1)/(1+t)
    def separate(z):
        pair = z.reshape(-1, 2, 8, z.shape[-1])
        return np.linalg.norm(pair[:, 0]-pair[:, 1], axis=-1) > 1e-10
    before = separate(sphere(q))
    stats = dict(nativeShare=share(s*s), bitShare=share(values**2),
                 counts=ladder(q)[0], null=nulls(b), pairs=before.size,
                 separated=before.sum())
    for name, pole, restricted in [("coverage", sphere(np.ones(8)), True),
                                   ("origin", np.array([0., 0., 1.]), False)]:
        y, gain = move(q, sphere, pole, restricted)
        new = separate(sphere(y))
        stats[name] = dict(improved=(gain > 1e-10).sum(), mean=gain.mean(),
                           lost=(before & ~new).sum(), rescued=(new & ~before).sum())
    if stats["bitShare"] >= .4:
        def phi(y):
            t = plane(y)[:, :1]/plane(b)[:, 0].std()
            a = t*np.arange(1, 5)
            return np.column_stack([np.ones(len(t)), np.cos(a), np.sin(a)])
        p = phi(b)
        curve = phi(q) @ np.linalg.solve(p.T@p+.01*np.eye(9), p.T@sphere(b))
        stats["curve"] = dict(separated=separate(curve).sum(),
                              meanResidual=np.linalg.norm(curve-sphere(q), axis=1).mean())
    return stats, q


def warp(x, p, s):
    h = x @ p[:, None]
    t = (x-h*p)*s/(1+h)
    r = (t*t).sum(1, keepdims=True)
    return (2*t+(1-r)*p)/(1+r)


def check_lens(x, k, p, s):
    a = warp(x, p, s) @ warp(k, p, s).T
    b = reciprocal(x, p, s) @ reciprocal(k, p, s).T
    c = 1-(1-x@k.T)*factor(x, p, s)[:, None]*factor(k, p, s)
    err = max(abs(a-b).max(), abs(a-c).max())
    assert err < 1e-12 and np.array_equal(b.argmax(1), c.argmax(1))
    return err


def factorial(x):
    # d, opening, voice, actor-last. O = direction XOR actor-last.
    cube = x.reshape(-1, 16, 1024)
    coef = hadamard(16) @ cube / 16
    energies = (coef**2).sum(2)
    np.testing.assert_allclose(energies.sum(1), 1., atol=1e-12)
    return energies.mean(0)
