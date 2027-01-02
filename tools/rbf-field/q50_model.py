"""Reference-only orientation features. No knowledge of construction or role at inference."""

import json
import sys
from itertools import product
from pathlib import Path

import numpy as np
from q48_data import digest, save
from q50_data import D
from scipy.optimize import minimize
from scipy.special import expit, softmax

EPS = 1e-10
Y, V, P = np.array(list(product([1, -1], repeat=3))).T
H = np.array([Y, P, Y * P, V, Y * V, P * V, Y * P * V], float)
F = np.repeat([1, -1], 8)
H4 = np.vstack([np.tile(H, 2), F, F * np.tile(Y, 2), np.tile(H[1:], 2) * F])
ACTIONS = (
    "fixed",
    "gated",
    "direct",
    "raw",
    "seven",
    "hybrid",
    "free",
    "nearestFit",
    "selector",
    "noOrder",
    "noVoice",
    "noMixed",
)
SINGLE = ("product", "voice", "mixed")
RIDGE = (0.003, 0.03, 0.3)
D0 = D.parent / "axis"


def load(f):
    return json.loads(f.read_text())


def unit(x):
    return x / np.linalg.norm(x, axis=-1, keepdims=True).clip(EPS)


def dot(a, b):
    return (a * b).sum(-1)


def margins(x, keys, h=H):
    # x [queries,d], keys [queries,8 or 16,d]. h excludes the constant.
    c = keys.mean(1)
    g = np.einsum("nd,nkd->nk", x - c, keys - c[:, None])
    s = g @ h.T / len(h.T)
    e = (s * s).sum(1)
    a, b = s[:, 1::2], s[:, 2::2]
    pair = a * a + b * b
    uv = np.stack((a * a - b * b, 2 * a * b), -1)
    uv /= np.where(pair > 0, pair, 1.0)[..., None]
    share = pair / np.where(e > 0, e, 1.0)[:, None]
    d = share * uv[..., 1]
    raw = 2 * a * b
    y = h[0]
    np.testing.assert_allclose(g.T.mean(0), 0, atol=1e-12)
    np.testing.assert_allclose(e, (g * g).mean(1), atol=1e-12)
    diff = 0.5 * (g[:, y > 0].var(1) - g[:, y < 0].var(1))
    err = np.max(abs(raw.sum(1) - diff))
    assert err < 1e-12
    np.testing.assert_allclose(
        uv[:, :, 1] * share, raw / np.where(e > 0, e, 1)[:, None], atol=1e-12
    )
    return s, raw, d, uv, share, err


def make(x, k, ref):
    # k [events,2 roles,2 voices,d], ref [events,2 constructions,8,d].
    sim = (x @ k.reshape(-1, k.shape[-1]).T).reshape(len(x), len(k), 2, 2)
    ev = sim.max((2, 3)).argmax(1)
    bank = ref[ev]
    simref = np.einsum("nd,nfkd->nfk", x, bank)
    router = softmax(120 * simref.max(2), axis=1)
    n = len(x)

    def reshape(z):
        return z.reshape(n, 2, *z.shape[1:])

    def mix(z):
        return np.einsum("nf,nfk->nk", router, reshape(z))

    s, raw, d, uv, share, err = margins(x.repeat(2, 0), bank.reshape(n * 2, 8, -1))
    _, _, seven, _, _, err4 = margins(x, bank.reshape(n, 16, -1), H4)
    norms = np.linalg.norm(H @ ref / 8, axis=-1)[ev].reshape(n * 2, 7)
    u = s / norms.clip(EPS)
    order, position = u[:, 2], u[:, 1]
    size = np.sqrt((s * s).sum(1, keepdims=True))
    # All gate covariates unchanged under a direction-slot exchange.
    z = np.column_stack(
        [
            abs(u[:, 1]),
            abs(u[:, 2]),
            size[:, 0],
            abs(u[:, 3]),
            share,
            abs(uv[:, :, 1]),
            abs(uv[:, :, 0]),
            norms[:, 1:3],
        ]
    )
    gates = np.column_stack(
        [np.ones(len(z)), np.repeat(np.eye(2)[None, :, :], n, axis=0).reshape(-1, 2), z]
    )

    def gated(a):
        return mix((a[:, :, None] * gates[:, None, :]).reshape(n * 2, -1))

    nn = simref.reshape(n, 2, 2, 4).max(-1)
    nngap = nn[:, :, 0] - nn[:, :, 1]
    sm = simref.reshape(n, 2, 2, 4) * 64
    high = sm.max(-1, keepdims=True)
    sm = (high[..., 0] + np.log(np.exp(sm - high).sum(-1))) / 64
    base = sim[np.arange(n), ev].max(2)
    fixed = mix(d)
    direct = gated(u[:, :1])
    features = {
        "fixed": fixed,
        "gated": gated(d),
        "direct": direct,
        "raw": gated(raw),
        "seven": seven,
        "nearestFit": gated(nngap.reshape(-1, 1)),
        "hybrid": np.column_stack([gated(d), direct]),
    }
    # Full quadratic readout deliberately lacks a directional symmetry prior.
    r, l = np.triu_indices(7)
    features["free"] = mix(s[:, r] * s[:, l] / (size * size).clip(1e-24))
    for j, name in enumerate(("noOrder", "noVoice", "noMixed")):
        features[name] = gated(np.delete(d, j, axis=1))
    product_score = fixed[:, 0]
    nearest = nn[:, :, 0].max(1) - nn[:, :, 1].max(1)
    features["selector"] = np.column_stack([router, mix(z), abs(product_score), abs(nearest)])
    unitSum = mix((u[:, 1::2] * u[:, 2::2]).sum(1, keepdims=True))[:, 0]
    # Displaced inversion and threshold at a common per-bank scale.
    delta = ref - ref.mean(2, keepdims=True)
    axes = unit(H[1:3] @ ref / 8)
    scale = (
        np.sqrt(((delta @ axes.swapaxes(-1, -2)) ** 2).sum(-1).mean(2))[ev].reshape(-1).clip(EPS)
    )
    o, t = order / scale, position / scale
    a = np.array(
        [0, 0.02, -0.02, 0.05, -0.05, 0.1, -0.1, 0.2, -0.2, 0.35, -0.35, 0.5, -0.5, 0.7, -0.7]
    )
    rr = (o * o + t * t)[:, None]
    quadratic = o[:, None] * (a * rr + (1 - 2 * a * a) * t[:, None] + a * (a * a - 1))
    linear = o[:, None] * (t[:, None] - a)
    scores = {
        "product": product_score,
        "voice": fixed[:, 1],
        "mixed": fixed[:, 2],
        "equal": fixed.sum(1),
        "unit": unitSum,
        "nearest": nearest,
        "neutral": base[:, 0] - base[:, 1],
        "power": np.zeros(n),
        "role": mix(u[:, :1])[:, 0],
        "routedNearest": dot(nngap, router),
        "soft": dot(sm[:, :, 0] - sm[:, :, 1], router),
    }
    diag = {
        "router": router,
        "uv": reshape(uv),
        "share": reshape(share),
        "signed": reshape(s),
        "unit": reshape(u),
        "seven": seven,
        "scale": reshape(scale),
        "varianceError": np.array([max(err, err4)]),
        "matched": nn,
        "quadratic": mix(quadratic),
        "threshold": mix(linear),
    }
    return ev, features, scores, diag


def fit(x, y, reg):
    scale = np.sqrt((x * x).mean(0)).clip(1e-10)
    x = x / scale

    def objective(w):
        a = -y * (x @ w)
        return (
            np.logaddexp(0, a).mean() + reg * (w @ w) / 2,
            x.T @ (-y * expit(a)) / len(y) + reg * w,
        )

    res = minimize(
        objective,
        np.zeros(x.shape[1]),
        jac=True,
        method="L-BFGS-B",
        options={"maxiter": 250, "gtol": 1e-8},
    )
    assert res.success
    return res.x / scale


def predict(features, scores, diag, model):
    out = dict(scores)
    for k, w in model["weights"].items():
        value = features[k] @ w
        if k == "selector":
            value = np.where(value > 0, scores["product"], scores["nearest"])
        out[k] = value
    for k in ("quadratic", "threshold"):
        out[k] = diag[k][:, model[k]]
    return out


def hist(root):
    frozen = load(D0 / "frozen.json")
    for i, h in enumerate(frozen["inputs"]):
        path = root / f"{i}.f32"
        assert digest(path) == h
        a = unit(np.fromfile(path, "<f4").astype(float).reshape(5, 54, -1))
        yield (
            a[:, 22:].reshape(5, 2, 16, -1).transpose(1, 0, 2, 3).reshape(160, -1),
            a[:, :4].reshape(5, 2, 2, -1),
            a[:, 6:22].reshape(5, 2, 8, -1),
        )


def collect(root, kind=None, seed=0):
    rng = np.random.default_rng(seed)
    groups = []
    for i, (x, k, ref) in enumerate(hist(root)):
        y = np.tile(np.repeat([1.0, -1.0], 8), 10)
        if i < 32:
            if kind == "role":
                y *= np.tile(np.repeat(rng.choice([1, -1], 5), 16), 2)
            if kind == "voice":
                ref = np.ascontiguousarray(ref)
                before = ref.copy()
                for row in ref.reshape(10, 2, 2, 2, -1):
                    for role, last in product(range(2), repeat=2):
                        if rng.integers(2):
                            row[role, :, last] = row[role, ::-1, last].copy()
                assert not np.array_equal(ref, before)
            if kind == "event":
                ref = np.roll(ref, rng.integers(1, 5), axis=0)
        ev, f, b, diag = make(x, k, ref)
        assert np.array_equal(ev, np.tile(np.repeat(np.arange(5), 16), 2))
        groups.append((f, b, {k: diag[k] for k in ("threshold", "quadratic")}, y))
    f, b, d = [
        {k: np.concatenate([z[j][k] for z in groups]) for k in groups[0][j]} for j in range(3)
    ]
    return f, b, d, np.concatenate([a[-1] for a in groups])


def rank(m, y):
    a = (m * y > EPS).reshape(-1, 160)[:, :80].reshape(-1, 2, 8)
    return [
        int(a.all(1).sum()),
        int(a.sum()),
        -int((m * y < -EPS).reshape(-1, 160)[:, :80].reshape(-1, 2, 8).all(1).sum()),
    ]


def train(groups, small=False):
    f, b, d, y = groups
    n = 32 * 160
    fold = (np.arange(n) // 160) % 4
    model = {"weights": {}, "reg": {}}
    for k in ("fixed", "gated") if small else ACTIONS:
        x = f[k][:n]
        truth = y[:n]
        if k == "selector":
            truth = np.sign(b["product"][:n]) * truth
            keep = b["nearest"][:n] * b["product"][:n] < 0
            x = np.column_stack([np.ones(n), x])
            f[k] = np.column_stack([np.ones(len(y)), f[k]])
        else:
            keep = np.ones(n, bool)
        loss = []
        for reg in RIDGE:
            pred = np.zeros(n)
            for j in range(4):
                use = (fold != j) & keep
                pred[fold == j] = x[fold == j] @ fit(x[use], truth[use], reg)
            loss.append(np.logaddexp(0, -pred[keep] * truth[keep]).mean())
        reg = RIDGE[np.argmin(loss)]
        model["reg"][k] = reg
        w = fit(x[keep], truth[keep], reg)
        if k == "selector":
            # The two routing probabilities sum to one.
            w[1:3] += w[0]
            w = w[1:]
            f[k] = f[k][:, 1:]
        model["weights"][k] = w.tolist()
    for k in d:
        model[k] = int(np.argmax((d[k][:n] * y[:n, None] > 0).sum(0)))
    calls = predict(f, b, d, model)
    cal = {k: rank(v[n:], y[n:]) for k, v in calls.items()}

    def pick(options):
        return max(options, key=cal.get)

    model.update(
        candidate=pick(["fixed", "gated"]),
        comparison=pick(["nearest", "product"]),
        single=pick(SINGLE),
        cal=cal,
    )
    return model


if __name__ == "__main__":
    result = train(collect(Path(sys.argv[1])))
    save(Path(sys.argv[2]), result)
    print(result["candidate"], result["comparison"], result["single"], result["cal"])
