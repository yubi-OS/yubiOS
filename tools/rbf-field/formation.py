"""Resolution and hierarchy sweeps. Run from the repository root."""

from itertools import combinations
import sys
import numpy as np
from scipy.spatial.distance import pdist
from scipy.special import softmax, xlogy
from scipy.sparse import csr_matrix
from formation_data import ROOT, NAMES, data, r, records, load

sys.path.insert(0, str(ROOT / "pilot"))
import field as f

sys.path.pop(0)
S = 2.0 ** np.arange(-1, 9.01, 0.5)


def panels():
    tree = data.read(ROOT.parent / "live-schema-hierarchy-2026-11-30.json")["items"]
    assert [q[0] for q in tree] == [q["term"] for q in f.rows]
    paths = [q[1].split(">")[1:] for q in tree]
    # A short path ends in its own terminal node. No true depth at inference.
    groups = {
        f"depth{i}": np.array([">".join(p[:i]) for p in paths]) for i in (1, 2, 3)
    }
    split = lambda mask: {k: v[mask] for k, v in groups.items()}
    yield "schema", f.c.unit(f.x[f.ref]), f.sources, split(f.ref), split(f.held)
    path = ROOT.parent / "repair"
    raw = (path / "vectors.f32").read_bytes()
    assert data.digest(raw) == data.read(path / "receipt.json")["sha256"]
    x = f.c.unit(np.frombuffer(raw, "<f4").reshape(-1, 1024))
    rows = data.read(path / "occupations.json")["rows"]
    groups = {
        k: np.array([row[0][:i] for row in rows])
        for k, i in [("major", 2), ("minor", 4), ("broad", 6)]
    }
    m = np.array([row[2] >= 0 for row in rows])
    for name, b in [("original", m), ("reverse", ~m)]:
        yield name, x[b], {"source": x[~b]}, split(b), split(~b)
    _, q, _, a = load()

    def parts(t):
        return {
            k: np.array([fn(x, v, y) for x, v, y in t])
            for k, fn in [
                ("pair", lambda x, v, y: " ".join(sorted((x, y)))),
                ("pairVerb", lambda x, v, y: " ".join(sorted((x, y)) + [v])),
                ("triple", lambda x, v, y: " ".join((x, v, y))),
                ("verb", lambda x, v, y: v),
                ("order", lambda x, v, y: str(x < y)),
            ]
        }

    yield "fresh", a, {"source": q}, parts(
        [tuple(t[:-1].split()) for t in data.anchors(NAMES)]
    ), parts([z[1:4] for z in records()])


def chart(R):
    pole = f.c.unit(R.mean(0, keepdims=True))[0]
    h = R @ pole
    a = np.mean((1 - h) / (1 + h)) ** -0.5
    lens = lambda x: f.c.lift(x, pole, a)
    return lens, float(
        np.median(pdist(R, "sqeuclidean")) / np.median(pdist(lens(R), "sqeuclidean"))
    )


def codes(v, y):
    names, idx = np.unique(v, return_inverse=True)
    lookup = {w: i for i, w in enumerate(names)}
    return idx, np.array([lookup.get(t, -1) for t in y]), names


def stable(p):
    # Earliest point at which the whole remaining suffix has its final winner.
    stable = np.logical_and.accumulate((p == p[-1])[::-1])[::-1]
    return stable.argmax(0)


def sweep(R, x, v, y, scale, rng):
    W = softmax((x @ R.T)[None, :, :] * (S * scale)[:, None, None], axis=-1)
    assert np.allclose(W.sum(-1), 1)
    result = {}
    details = {}
    onset = {}
    perm = rng.permutation(len(R))
    for name in v:
        idx, t, names = codes(v[name], y[name])
        H = csr_matrix(
            (np.ones(len(idx)), (np.arange(len(idx)), idx)),
            shape=(len(idx), len(names)),
        )
        cent = r.unit((H.T @ R))

        def group(h):
            return (h.T @ W.reshape(-1, len(R)).T).T.reshape(len(S), len(x), -1)

        P = group(H)
        assert np.allclose(P.sum(-1), 1)
        pred = P.argmax(-1)
        hit = pred == t
        conf = P.max(-1)
        start = stable(pred)
        onset[name] = start
        strong = np.logical_and.accumulate(((conf >= 0.8) & (pred == pred[-1]))[::-1])[
            ::-1
        ]
        entropy = -xlogy(P, P).sum(-1).mean(1) / np.log(2)
        null = group(H[perm])
        result[name] = dict(
            classes=len(names),
            support=int(sum(t >= 0)),
            centroid=int(sum((x @ cent.T).argmax(1) == t)),
            hits=hit.sum(1).tolist(),
            shuffled=(null.argmax(-1) == t).sum(1).tolist(),
            bits=entropy.round(6).tolist(),
            drop=float(S[np.argmax(-np.diff(entropy))] * 2**0.25),
            median=float(np.median(S[start])),
            stableCorrect=int(hit[-1].sum()),
            unresolved=int(sum(~strong[-1])),
            confidentWrong=int(sum(strong[-1] & ~hit[-1])),
            lastOnly=int(sum(start == len(S) - 1)),
        )
        details[name] = dict(
            keys=names.tolist(),
            target=t.tolist(),
            final=pred[-1].tolist(),
            stable=start.tolist(),
            confident=np.where(strong[-1], strong.argmax(0), -1).tolist(),
            changes=[
                [[int(i), int(p[i])] for i in np.where(np.r_[True, p[1:] != p[:-1]])[0]]
                for p in pred.T
            ],
        )
    pairs = {}
    for a, b in combinations(list(v)[:3], 2):
        diff = onset[a] - onset[b]
        pairs[a + "-" + b] = [
            int(sum(diff < 0)),
            int(sum(diff == 0)),
            int(sum(diff > 0)),
        ]
    return dict(levels=result, earlierSameLater=pairs), details


def geometry(R, X, v, y):
    idx, t, names = codes(v, y)
    H = np.eye(len(names))[idx]

    def test(r0, x0):
        return int(sum((r.unit(x0) @ r.unit(H.T @ r0).T).argmax(1) == t))

    mu = R.mean(0)
    _, _, U = np.linalg.svd(R - mu, full_matrices=False)
    Z = (R - mu) @ U.T
    Q = (X - mu) @ U.T
    prefix = {
        str(j): test(Z[:, :j], Q[:, :j])
        for j in sorted(
            {min(k, len(Z) - 1) for k in [2, 3, 6, 12, 24, 48, 96, 192, len(Z)]}
        )
    }

    def sphere(z):
        a = z[:, :2] / np.sqrt((Z[:, :2] ** 2).sum(1).mean())
        b = (a * a).sum(1, keepdims=True)
        return np.column_stack([2 * a, 1 - b]) / (1 + b)

    def basis(z):
        p = np.pi * (z[:, :1] - Z[:, 0].min()) / np.ptp(Z[:, 0])
        return np.column_stack(
            [np.ones(len(z)), np.sin(p * np.arange(1, 9)), np.cos(p * np.arange(1, 9))]
        )

    B = basis(Z)
    fit = np.linalg.solve(B.T @ B + 0.01 * np.eye(B.shape[1]), B.T @ R)
    z = B @ fit
    q = basis(Q) @ fit
    rank1 = mu + Q[:, :1] @ U[:1]
    return dict(
        raw=test(R, X),
        prefix=prefix,
        sphere=test(sphere(Z), sphere(Q)),
        curve=test(z, q),
        curveCos=float(np.mean((r.unit(q) * X).sum(1))),
        rankOneCos=float(np.mean((r.unit(rank1) * X).sum(1))),
        pc12=float(Z[:, :2].var(0).sum() / Z.var(0).sum()),
    )


if __name__ == "__main__":
    result = dict(scale=S.tolist())
    for name, R, X, v, y in panels():
        lens, scale = chart(R)
        result[name] = dict(ratio=scale)
        for mode, transform, g in [
            ("native", lambda x: x, 1.0),
            ("matched", lens, scale),
        ]:
            for k, x in X.items():
                key = mode + "-" + k
                a, details = sweep(
                    transform(R), transform(x), v, y, g, np.random.default_rng(4302)
                )
                root = next(iter(v))
                a["charts"] = geometry(transform(R), transform(x), v[root], y[root])
                result[name][key] = a
                data.save(ROOT / f"trace-{name}-{key}.json", details)
                print(
                    name,
                    key,
                    [
                        (n, m["support"], m["centroid"], m["hits"][-1], m["unresolved"])
                        for n, m in a["levels"].items()
                    ],
                    a["earlierSameLater"],
                )
    data.save(ROOT / "formation.json", result)
