"""Which graph modes carry the signed family field? Fixed cut of eight nonstationary modes."""

from field import sources, c, frame, hot, x, ref, held, rows, families, Path, np, json
from scipy.linalg import subspace_angles
from scipy.spatial.distance import pdist


def study(R, S):
    gamma = 0.5 / np.median(pdist(R, "sqeuclidean"))
    kernel = lambda X: np.exp(-gamma * np.maximum(0, 2 - 2 * X @ R.T))
    K = kernel(R)
    d = K.sum(1)
    B = K / np.sqrt(d[:, None] * d[None, :])
    val, U = np.linalg.eigh(B)
    val, U = val[::-1], U[:, ::-1]
    assert np.linalg.norm(B @ np.sqrt(d) - np.sqrt(d)) < 1e-8
    assert abs(val[0] - 1) < 1e-10 and val[-1] > -1e-10
    # Weighted orthonormal modes in reference-function space.
    V = U / np.sqrt(d)[:, None]
    P = U.T * np.sqrt(d)[None, :]
    rng = np.random.default_rng(260342)

    def share(h):
        co = P @ h
        energy = (co**2).sum(1)
        return energy[1:9].sum() / energy[1:].sum()

    observed = share(hot)
    null = np.array([share(hot[rng.permutation(len(R))]) for _ in range(999)])
    z = dict(
        gamma=gamma,
        laplacian=(1 - val[:12]).tolist(),
        fraction=observed,
        nullMean=float(null.mean()),
        p=(1 + int((null >= observed).sum())) / 1000,
    )
    random = [rng.choice(np.arange(1, len(R)), 8, replace=False) for _ in range(199)]
    for name, X in S.items():
        Kx = kernel(X)
        W = Kx / Kx.sum(1, keepdims=True)
        p = W @ hot
        assert np.max(abs(p - (W @ V) @ (P @ hot))) < 1e-10
        # Reweight to uniform family priors. Ablate unnormalized scores.
        C = hot / hot.sum(0)
        A = W @ V
        M = P @ C
        full = W @ C
        low = A[:, 1:9] @ M[1:9]
        dc = A[:, :1] @ M[:1]
        truth = np.array([families.index(rows[i]["family"]) for i in held])
        hits = lambda scores: int((scores.argmax(1) == truth).sum())
        ablations = [hits(full - A[:, ix] @ M[ix]) for ix in random]
        z[name] = dict(
            full=hits(full),
            minus8=hits(full - low),
            only8andDC=hits(dc + low),
            randomMean=float(np.mean(ablations)),
            randomRange=np.percentile(ablations, [2.5, 97.5]).tolist(),
            negativeScoresAfterRemoval=int(((full - low) < 0).sum()),
        )
    return z, U[:, 1:9]


out = {}
bases = []
for name, transform in [("native", lambda z: z), ("lens", frame.chart)]:
    R = transform(c.unit(x[ref]))
    S = {k: transform(v) for k, v in sources.items()}
    out[name], U = study(R, S)
    bases.append(U)
out["cos2"] = np.cos(subspace_angles(*bases)) ** 2
out["cos2"] = out["cos2"].tolist()
print(out)
Path(__file__).with_suffix(".json").write_text(json.dumps(out, indent=2) + "\n")
