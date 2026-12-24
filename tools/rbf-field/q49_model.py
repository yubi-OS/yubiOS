"""Q49. All fitting uses historical data. The receiver consumes one row at a time."""

import sys
from pathlib import Path

import numpy as np
import torch
from q48_data import D as OLD
from q48_data import digest, save
from q48_model import inputs, load, reference
from q48_torch import tensor
from q49_data import D, block
from scipy.optimize import nnls
from scipy.special import softmax

EPS = 1e-10
LOCK = load(OLD / "model.json")
SPEC = ("identity", "shared", "capacity", "noAxis", "noSign", "noSize", "full")
# The final nine blocks are three repeated predicate menus held out by family.
CAL = [i for i in range(18, 54) if i % 12 >= 9]
FIT = [i for i in range(54) if i not in CAL]


def matrix(root, name):
    a = np.fromfile(root / f"{name}.f32", "<f4").reshape(-1, 1024).astype(float)
    norm = np.linalg.norm(a, axis=1, keepdims=True)
    if not np.isfinite(norm).all() or (norm < EPS).any():
        raise ValueError("bad vector")
    return a / norm


def test_inputs(root, i):
    a = matrix(root, i)
    assert len(a) == 256
    vis = np.array(block(i)[3])
    keys, spare = a[:48].reshape(2, 6, 4, 1024)
    ids = (2 * vis[:, None] + [0, 1]).ravel()
    return a[48:148], a[148:244], a[244:], keys[vis], spare[vis], ids


def center(k):
    a, b = k.reshape(-1, 2, 2, 1024).mean(2).transpose(1, 0, 2)
    return (a + b) / 2, (a - b) / 2


def features(x, k, raw):
    # Max across voices AND roles fixes the unordered event for all proposed methods.
    r = raw.reshape(len(x), -1, 2, 2)
    ev = r.max((2, 3)).argmax(1)
    v = r[np.arange(len(x)), ev]
    gap = v[:, 0] - v[:, 1]
    m = v[:, 0].max(1) - v[:, 1].max(1)
    c, t = center(k)
    # Every feature here changes sign under a swap of the candidate slots.
    odd = np.column_stack([gap, m, gap * (v[:, :, 0].sum(1) - v[:, :, 1].sum(1))[:, None]])
    return ev, x - c[ev], t[ev], odd


def ridge(x, y, reg):
    return np.linalg.solve(x.T @ x + reg * np.eye(x.shape[1]), x.T @ y)


def grammar(x, W):
    return softmax(6 * x @ W, axis=1)


def transform(delta, prob, L, R):
    if not len(L):
        return delta
    if len(L) == 1:
        return delta + (delta @ L[0]) @ R[0]
    return delta + sum(prob[:, j, None] * ((delta @ l) @ r) for j, (l, r) in enumerate(zip(L, R)))


def statistics(z, t):
    length = np.linalg.norm(z, axis=1)
    strength = np.linalg.norm(t, axis=1)
    dot = np.einsum("ij,ij->i", z, t) / strength.clip(EPS)
    cos = dot / length.clip(EPS)
    ok = (length > EPS) & (strength > EPS) & (np.abs(cos) > EPS)
    return np.column_stack((cos, dot)), ok


def learn(delta, t, p, y, spec, rank, penalty, seed):
    if spec == "identity":
        return np.empty((0,)), np.empty((0,))
    if spec in ("shared", "capacity"):
        rank *= 4 if spec == "capacity" else 1
        p = np.ones((len(p), 1))
    # Optimize in float64. Fields are additive, and all 1,024 coordinates are retained.
    gen = torch.Generator().manual_seed(seed)
    L = (
        torch.randn(len(p.T), 1024, rank, generator=gen, dtype=torch.double) * 0.02
    ).requires_grad_()
    R = torch.zeros(len(p.T), rank, 1024, dtype=torch.double, requires_grad=True)
    X, T, P, Y = map(tensor, (delta, t, p, y))
    size = T.norm(dim=1)
    Q = T / size[:, None].clamp_min(EPS)
    opt = torch.optim.Adam([L, R], lr=0.012)
    for _ in range(18):
        opt.zero_grad()
        z = X + sum(((X @ l) * w[:, None]) @ r for l, r, w in zip(L, R, P.T))
        mag = z.norm(dim=1)
        s = (z * Q).sum(1) / mag.clamp_min(EPS)
        loss = (
            penalty * (L.square().sum() + R.square().sum())
            + (spec != "noAxis") * (1 - s.square()).mean()
            + (spec != "noSign") * 3 * torch.relu(0.15 - Y * s).mean()
            + (spec != "noSize") * 0.06 * torch.log((mag + EPS) / (size + EPS)).square().mean()
        )
        loss.backward()
        opt.step()
    return L.detach().numpy(), R.detach().numpy()


def expanded(odd, p, v):
    return np.einsum("ij,ik->ijk", p, np.column_stack((odd, v))).reshape(len(p), -1)


def train(root, order, null=None, seed=491):
    torch.set_num_threads(1)
    hs = load(OLD / "plan.json")["inputs"]
    rep = load(D.parent / "order/blocks.json")["inputs"]
    reference(root)  # Validate the historical reference files.
    groups, extra, fit = [], [], []
    for i in FIT + CAL:
        assert digest(root / f"{i}.f32") == hs[str(i)]
        x, k, ids, *_ = inputs(root, i)
        x = x[:96].reshape(12, 8, 1024)[ids].reshape(-1, 1024)
        raw = (x @ k.reshape(-1, 1024).T).reshape(len(x), -1, 2)
        ev, delta, t, odd = features(x, k, raw)
        # Historical fit requires correct unordered retrieval for every row.
        true = np.arange(len(x)) // 16
        assert np.array_equal(true, ev)
        fit.append((x, delta, t, odd))
        groups += [(i % (4 if i < 12 else 2 if i < 18 else 12)) % 3] * len(x)
    # The order study contributes grammar labels only. There are no matching key banks.
    for i, h in enumerate(rep):
        assert digest(order / f"{i}.f32") == h["vectors"]
        extra.append(matrix(order, i))
    ex = np.vstack(extra)
    x, d, t, o = [np.vstack(v) for v in zip(*fit)]
    n = len(FIT) * 80
    group = np.array(groups[:n])
    g = np.eye(4)[np.arange(len(x)) % 4]
    y = 1.0 - 2 * ((np.arange(len(x)) // 8) % 2)
    e = np.eye(4)[np.arange(len(ex)) % 4]
    # Supplemental nulls refit the classifier within development blocks.
    rng = np.random.default_rng(seed)
    if null == "grammar":
        for start in range(0, n, 80):
            rng.shuffle(g[start : start + 80])
        start = 0
        for extra_rows in extra:
            rng.shuffle(e[start : start + len(extra_rows)])
            start += len(extra_rows)
    if null == "role":
        y[:n] *= np.repeat(rng.choice([-1, 1], n // 16), 16)
    prior = ex.T @ ex + 0.15 * np.eye(1024)
    targets = ex.T @ e

    def classifier(mask):
        a = x[:n][mask]
        return np.linalg.solve(prior + a.T @ a, targets + a.T @ g[:n][mask])

    W = classifier(np.ones(n, bool))
    p = grammar(x, W)
    for f in range(3):
        ix = group == f
        p[:n][ix] = grammar(x[:n][ix], classifier(~ix))

    def paired(m):
        a = (m[n:] * y[n:] > 0).reshape(-1, 2, 8)
        assert a.size == 80 * len(CAL)
        return [int(a.all(1).sum()), int(a.sum())]

    def build(spec, rank, penalty, shuffle=None):
        pp, yy = p.copy(), y.copy()
        rng = np.random.default_rng(491)
        if shuffle == "role":
            yy[:n] *= np.repeat(rng.choice([-1, 1], n // 16), 16)
        if shuffle == "grammar":
            pp[:n] = pp[rng.permutation(n)]
        v = np.empty((len(x), 2))
        for f in range(4):
            use = np.where(group != f)[0]
            test = np.where(group == f)[0] if f < 3 else np.arange(n, len(x))
            L, R = learn(d[use], t[use], pp[use], yy[use], spec, rank, penalty, 4905 + f)
            v[test] = statistics(transform(d[test], pp[test], L, R), t[test])[0]
        # Bias targets are the pair means of predictions made by held-out maps.
        w = nnls(v[:n], yy[:n])[0]
        m = v @ w
        B = np.repeat(m[:n].reshape(-1, 2, 8).mean(1)[:, None, :], 2, axis=1).reshape(-1)
        b = expanded(o, pp, v)
        scale = b[:n].std(0).clip(1e-7)
        coef = ridge(b[:n] / scale, B, 100.0) / scale
        pred = m - b @ coef
        return {"L": L, "R": R, "w": w, "coef": coef}, paired(pred)

    trials = []
    for rank, reg in [(4, 0.0003), (8, 0.0001)]:
        h, count = build("full", rank, reg)
        trials.append((count, rank, reg, h))
    count, rank, reg, full = max(trials, key=lambda a: a[0])
    if null:
        return {
            "seed": seed,
            "rank": rank,
            "pairs": count[0],
            "calls": count[1],
            "grid": [row[:3] for row in trials],
        }
    arrays = {"W": W}
    report = {}
    for name in SPEC + ("shuffleRole", "shuffleGrammar"):
        if name == "full":
            h, counting = full, count
        elif name.startswith("shuffle"):
            h, counting = build("full", rank, reg, name[7:].lower())
        else:
            h, counting = build(name, rank, reg)
        arrays.update({name + "_" + key: value for key, value in h.items()})
        report[name] = counting
    # Bias-only baseline with the nearest margin in its original units.
    m = o[:, 2]
    bm = np.repeat(m[:n].reshape(-1, 2, 8).mean(1)[:, None, :], 2, 1).ravel()
    b = expanded(o, p, np.empty((len(o), 0)))
    scale = b[:n].std(0).clip(1e-7)
    arrays["bias"] = ridge(b[:n] / scale, bm, 100.0) / scale
    # Matched two-weight positive rescaling of nearest preserves order.
    mm = np.column_stack([m, m * np.abs(m)])
    arrays["calibrated"] = nnls(mm[:n], y[:n])[0]
    simple = {
        "nearest": m,
        "flip": m * np.where(p[:, [1, 3]].sum(1) > 0.5, -1, 1),
        "bias": m - b @ arrays["bias"],
        "calibrated": mm @ arrays["calibrated"],
    }
    ranking = {k: paired(a) for k, a in simple.items()}
    meta = {
        "rank": rank,
        "reg": reg,
        "grid": [a[:3] for a in trials],
        "fit": FIT,
        "cal": CAL,
        "simple": max(ranking, key=ranking.get),
        "simpleDev": ranking,
        "dev": report,
        "denominator": [len(CAL) * 40, len(CAL) * 80],
        "grammarCorrect": int((p[n:].argmax(1) == g[n:].argmax(1)).sum()),
    }
    return arrays, meta


def read(x, k, raw, A, known=None):
    ev, d, t, o = features(x, k, raw)
    p = grammar(x, A["W"]) if known is None else known
    m = o[:, 2]
    adjusted = m - expanded(o, p, np.empty((len(o), 0))) @ A["bias"]
    out = {
        "flip": m * np.where(p[:, [1, 3]].sum(1) > 0.5, -1, 1),
        "bias": adjusted,
        "calibrated": np.column_stack([m, m * abs(m)]) @ A["calibrated"],
    }
    for tag in SPEC + ("shuffleRole", "shuffleGrammar"):
        L, R, w, coef = [A[tag + "_" + key] for key in ("L", "R", "w", "coef")]
        z = transform(d, p, L, R)
        v, ok = statistics(z, t)
        margin = v @ w
        correction = expanded(o, p, v) @ coef
        out[tag] = np.where(ok, margin - correction, 0.0)
        if tag == "full":
            out.update(
                noBias=np.where(ok, margin, 0.0),
                unit=v[:, 0],
                length=v[:, 1],
                noLength=np.where(ok, v[:, 0] * w[0] - correction, 0.0),
                axisOnly=np.zeros(len(x)),
            )
            details = {"z": z, "anchor": t, "projection": v, "correction": correction, "prob": p}
    winners = {n: np.where(abs(v) > EPS, ev * 2 + (v < 0), -1) for n, v in out.items()}
    return winners, out, details


if __name__ == "__main__":
    a, meta = train(Path(sys.argv[1]), Path(sys.argv[2]))
    dest = Path(sys.argv[3])
    np.savez(dest / "maps.npz", **a)
    save(dest / "fit.json", meta)
    print(meta)
