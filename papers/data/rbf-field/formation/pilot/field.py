"""Analytic VP extension of the Q13/Q39 bank. Does not modify the PR."""

import sys, json, lzma
from pathlib import Path
import numpy as np
from scipy.special import softmax, xlogy
from scipy.linalg import eigh

sys.path.insert(0, str(Path("tools/rbf-field").resolve()))
import condition as c

rows, x, ref, held = c.bank()
frame = c.Frame()
families = frame.topics
hot = frame.hot
assert len(ref) == 404 and len(held) == 254 and len(families) == 6


def returned(arm):
    j = json.loads((c.ARCHIVE / (arm + ".json")).read_text())
    assert j["terms"] == [rows[i]["term"] for i in held]
    texts = list(
        dict.fromkeys(
            s
            for mode in ("direct", "profile")
            for k in ("field", "q15", "q16")
            for s in j[mode][k]
        )
    )
    b = np.frombuffer(
        lzma.decompress((c.ARCHIVE / (arm + ".f32.xz")).read_bytes()), "<f4"
    ).reshape(-1, 1024)
    assert len(b) == len(texts)
    return c.unit(b[[texts.index(s) for s in j["direct"]["field"]]])


sources = {"source": c.unit(x[held]), "D": returned("D"), "E": returned("E")}


def entropy(p):
    return -np.sum(xlogy(p, p), axis=-1) / np.log(2)


def r(v):
    return round(float(v), 7)


def summarize(probs):
    pred = probs.argmax(1)
    truth = np.array([families.index(rows[i]["family"]) for i in held])
    return {
        "hits": int(sum(pred == truth)),
        "trueMass": r(probs[np.arange(len(held)), truth].mean()),
        "macro": r(np.mean([np.mean(pred[truth == i] == i) for i in range(6)])),
    }


def forward(R, S):
    """Exact reference posterior at each noised sample. Paired random numbers across sources."""
    G = R @ R.T
    eps = np.random.default_rng(3422603).normal(size=(16, len(held), 1024)) @ R.T
    grid = 2.0 ** np.arange(-1, 9.01, 0.5)
    out = {}
    for name, X in S.items():
        dots = X @ R.T
        table = []
        for s in grid:
            w = softmax(s * dots + np.sqrt(s) * eps, axis=2)
            p = w @ hot
            # Var decomposition under the posterior over references
            q = softmax(s * dots, axis=1)
            m = q @ R
            family = q @ hot
            bt = sum(
                ((q * hot[:, j]) @ R) ** 2 / family[:, j, None] for j in range(6)
            ).sum(1) - (m * m).sum(1)
            total = 1 - (m * m).sum(1)
            assert np.all(bt > -1e-10) and np.all(total - bt > -1e-10)
            table.append(
                dict(
                    s=r(s),
                    familyBits=r(entropy(p).mean()),
                    itemBits=r(entropy(w).mean()),
                    withinBits=r((entropy(w) - entropy(p)).mean()),
                    noiseless=summarize(family),
                    fisherShare=r(bt.sum() / total.sum()),
                    **summarize(p.mean(0))
                )
            )
        peaks = {
            name: float(np.sqrt(grid[i] * grid[i + 1]))
            for name in ["familyBits", "itemBits", "withinBits"]
            for i in [np.argmax(-np.diff([a[name] for a in table]))]
        }
        out[name] = dict(peak=peaks, table=table)
    return out


def posterior(z, s, loo=False):
    a = z * s
    if loo:
        np.fill_diagonal(a, -np.inf)
    return softmax(a, axis=1)


def select(G, grid):
    """Use only references, excluding the query itself from each evolving mixture."""
    z = G.copy()
    rates = []
    H = []
    for s, t in zip(grid, grid[1:]):
        w = posterior(z, s, True)
        H.append(r(entropy(w @ hot).mean()))
        lambdas = []
        for p in w:
            # Nonzero spectrum of weighted covariance via centered reference Gram
            m = G @ p
            K = G - m[:, None] - m[None, :] + p @ m
            root = np.sqrt(p)
            A = K * root[:, None] * root[None, :]
            l = eigh(
                A,
                eigvals_only=True,
                subset_by_index=[len(p) - 1] * 2,
                check_finite=False,
            )[0]
            lambdas.append(s * l - 1)
        rates.append(r(np.median(lambdas)))
        z = (s / t) * z + (1 - s / t) * (w @ G)
    H.append(r(entropy(posterior(z, grid[-1], True) @ hot).mean()))
    return dict(
        rate=rates,
        entropy=H,
        soft=int(np.argmin(np.abs(rates))),
        drop=int(np.argmax(-np.diff(H))),
    )


def pulse(G, X, guidance, grid, scale, j):
    z = X.copy()
    for i, (s, t) in enumerate(zip(grid, grid[1:])):
        if i == j:
            z += scale * guidance
        z = (s / t) * z + (1 - s / t) * (posterior(z, s) @ G)
    return posterior(z, grid[-1]) @ hot


def audit(R, G):
    # Check the transformed-clock derivative along a reference contrast against central differences.
    s = 8.0
    v = R[0] - R[1]
    y = R[2]
    f = lambda u: softmax(s * (R @ u)) @ R - u
    p = softmax(s * (R @ y))
    vec = s * ((p * (R @ v - p @ (R @ v))) @ R) - v
    err = np.linalg.norm(vec - (f(y + 1e-5 * v) - f(y - 1e-5 * v)) / 2e-5)
    assert err < 1e-7
    return r(err * 1e9)


def study(R, S):
    grid = np.geomspace(4, 256, 25)
    G = R @ R.T
    diag = select(G, grid)
    print("reference timing", diag, flush=True)
    out = dict(grid=grid.tolist(), select=diag, derivativeErrorTimes1e9=audit(R, G))
    for name, X in S.items():
        initial = X @ R.T
        source = S["source"] @ R.T

        def measure(q):
            return dict(
                **summarize(q),
                shift=r(np.abs(q - base).sum(1).mean() / 2),
                flips=int((q.argmax(1) != base.argmax(1)).sum())
            )

        base = pulse(G, initial, source, grid, 0, -1)
        alltimes = [
            measure(pulse(G, initial, source, grid, 0.05, j)) for j in range(24)
        ]
        conditions = dict(
            base=measure(base),
            soft=alltimes[diag["soft"]],
            drop=alltimes[diag["drop"]],
            randomTime={k: r(np.mean([a[k] for a in alltimes])) for k in alltimes[0]},
            shifted=measure(
                pulse(G, initial, np.roll(source, 1, axis=0), grid, 0.05, diag["soft"])
            ),
        )
        alt = np.geomspace(4, 256, 49)
        refined = [
            pulse(G, initial, source, alt, 0.05, j * 2)
            for j in [-1, diag["soft"], diag["drop"]]
        ]
        print(name, conditions, flush=True)
        out[name] = dict(
            conditions=conditions,
            alltimes=alltimes,
            refined=[summarize(a) for a in refined],
        )
    return out


if __name__ == "__main__":
    for name, transform in [("native", lambda z: z), ("lens", frame.chart)]:
        R = transform(c.unit(x[ref]))
        S = {k: transform(v) for k, v in sources.items()}
        out = forward(R, S)
        print(name, [(k, v["peak"]) for k, v in out.items()], flush=True)
        Path(__file__).with_name(name + "-noise.json").write_text(
            json.dumps(out, indent=2) + "\n"
        )
        Path(__file__).with_name(name + "-pulse.json").write_text(
            json.dumps(study(R, S), indent=2) + "\n"
        )
