"""Scale test selected after the Schema scan. O*NET is a transfer check on familiar data."""

import hashlib
from field import (
    rows,
    x,
    ref,
    held,
    sources,
    hot,
    c,
    r,
    entropy,
    Path,
    json,
    np,
    softmax,
)
from scipy.spatial.distance import pdist


def experiment(R, S, H):
    pole = c.unit(R.mean(0, keepdims=True))[0]
    h = R @ pole
    power = np.mean((1 - h) / (1 + h)) ** (-0.5)
    lift = lambda a: c.lift(a, pole, power)
    B = lift(R)
    ratio = np.median(pdist(R, "sqeuclidean")) / np.median(pdist(B, "sqeuclidean"))
    scale = lambda X: 2 * power / (1 + X @ pole + power**2 * (1 - X @ pole))
    n = len(next(iter(S.values())))
    eps = np.random.default_rng(34243).normal(size=(16, n, 1024))
    noises = [eps @ R.T, eps @ B.T]
    out = dict(
        ratio=r(ratio), power=r(power), grid=(2.0 ** np.arange(-1, 9.01, 0.5)).tolist()
    )
    for name, X in S.items():
        Y = lift(X)
        a = X @ R.T
        b = Y @ B.T
        assert np.allclose(1 - b, (1 - a) * np.outer(scale(X), scale(R)), atol=1e-10)

        def evaluate(dots, eta, s):
            w = softmax(s * dots + np.sqrt(s) * eta, axis=-1)
            p = w @ H
            return entropy(p).mean(), p.mean(0)

        seen = []
        for s in out["grid"]:
            triplet = [
                evaluate(a, noises[0], s),
                evaluate(b, noises[1], s),
                evaluate(b, noises[1], s * ratio),
            ]
            seen.append(
                dict(
                    entropy=[r(v[0]) for v in triplet],
                    changes=[
                        int(np.sum(triplet[0][1].argmax(1) != z[1].argmax(1)))
                        for z in triplet[1:]
                    ],
                    tv=[
                        r(np.abs(triplet[0][1] - z[1]).sum(1).mean() / 2)
                        for z in triplet[1:]
                    ],
                )
            )
        z = np.array([v["entropy"] for v in seen])
        out[name] = dict(
            meanAbsBits=[r(v) for v in np.abs(z[:, 0:1] - z[:, 1:]).mean(0)],
            meanTV=[r(v) for v in np.mean([v["tv"] for v in seen], axis=0)],
            meanChanged=[r(v) for v in np.mean([v["changes"] for v in seen], axis=0)],
            table=seen,
        )
        print(n, name, ratio, str(out[name])[:153], flush=True)
    return out


base = c.ROOT / "repair"
meta = json.loads((base / "receipt.json").read_text())
bits = (base / "vectors.f32").read_bytes()
assert hashlib.sha256(bits).hexdigest() == meta["sha256"]
R = c.unit(np.frombuffer(bits, "<f4").reshape(-1, 1024))
occ = json.loads((base / "occupations.json").read_text())["rows"]
group = np.array([row[0][:2] for row in occ])
H = np.eye(22)[np.unique(group, return_inverse=True)[1]]
fit = np.array([row[2] >= 0 for row in occ])
out = dict(schema=experiment(c.unit(x[ref]), sources, hot))
for name, m in [("original", fit), ("reverse", ~fit)]:
    out[name] = experiment(R[m], {"source": R[~m]}, H[m])
Path(__file__).with_suffix(".json").write_text(json.dumps(out, indent=2) + "\n")
