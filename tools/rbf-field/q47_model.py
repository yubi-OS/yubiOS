"""Common-rule forecasts. No test returns, source state or query labels."""

from pathlib import Path
import numpy as np
from q46_model import (
    bank,
    OUT,
    matrix,
    historical,
    design,
    pair_features,
    load,
)
from q45_policy import read, predict
from q46_freeze import simple
from q45_data import save, digest
from decoder import lift

D = OUT.parent / "q47"
HEADS = ("native", "phase")
RULES = ("passive", "active", "clausePassive", "clauseActive")
TARGETS = (
    "pair",
    "repair",
    "harm",
    "sameWrong",
    "collapse",
    "swap",
    "other",
    "rhoNative",
    "rhoPhase",
)
GRID = [0, 0.025, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5]


def logit(x, y):
    from scipy.optimize import minimize
    from scipy.special import expit

    mu = x.mean(0)
    sd = x.std(0).clip(1e-8)
    z = np.column_stack([np.ones(len(x)), (x - mu) / sd])
    penalty = np.r_[0.1, np.full(x.shape[1], 48.0)]

    def objective(b):
        u = z @ b
        return (
            np.logaddexp(0, u).sum() - y @ u + 0.5 * (penalty * b) @ b,
            z.T @ (expit(u) - y) + penalty * b,
        )

    opt = minimize(objective, np.zeros(z.shape[1]), jac=True, method="L-BFGS-B")
    assert opt.success
    w = opt.x[1:] / sd
    return np.r_[opt.x[0] - mu @ w, w]


REF = Path("val/group")


def forms(folder, ids):
    return np.stack(
        [
            matrix(folder, name).reshape(24, 2, -1)[ids, voice]
            for name in ("returns", "alternate")
            for voice in (1, 0)
        ],
        1,
    ).reshape(-1, 2, 4, 1024)


def margins(s):
    # direction x rendering, scores ordered using one common candidate convention
    n = len(s) // 8
    a = s.reshape(n, 2, 4, n, 2)
    i = np.arange(n)
    own = a[i, :, :, i, :]
    m = own[..., 0] - own[..., 1]
    A = (m[:, 0] - m[:, 1]) / 2
    B = m.mean(1)
    rho = A - abs(B)
    np.testing.assert_allclose(rho, np.minimum(m[:, 0], -m[:, 1]), atol=1e-12)
    other = np.where(np.eye(n, dtype=bool)[:, None, None, :, None], -np.inf, a).max(
        (3, 4)
    )
    return np.stack([A, B, rho, (own.max(3) - other).min(1)], -1)


def outcomes(pred, ms):
    # readers x events x directions x rules
    gold = np.arange(pred.shape[1] * 2).reshape(1, -1, 2, 1)
    ok = (pred == gold).all((0, 2))
    same = ((pred[0] == pred[1]) & (pred[0] != gold[0])).any(1)
    collapse = (pred[:, :, 0] == pred[:, :, 1]).any(0)
    swap = (pred == (gold ^ 1)).all(2).any(0)
    other = (pred // 2 != gold // 2).any((0, 2))
    return np.stack(
        [
            ok,
            ok & ~ok[:, :1],
            ~ok & ok[:, :1],
            same,
            collapse,
            swap,
            other,
            ms[0, ..., 2] > 0,
            ms[1, ..., 2] > 0,
        ],
        -1,
    )


def features(model, k):
    # Both neutral voices in each design, symmetric in actor and patient.
    z = pair_features(design(model, k)).reshape(len(k), 2, -1)
    half = z.shape[-1] // 2
    radius = lift(k.reshape(-1, 1024), model.pole, 2 * model.Q).reshape(k.shape)
    sep = 1 - (radius[:, :2] * radius[:, 2:]).sum(2)
    g = np.concatenate([z[:, :, : half - 5], z[:, :, half:-5], sep[:, :, None]], 2)
    info = np.concatenate([z[:, :, half - 5 : half], z[:, :, -5:]], 2)
    return dict(margin=z[:, :, [0]], geometry=g, full=np.concatenate([g, info], 2))


def development(i):
    model = historical(REF)
    k, ids = bank(Path("val") / str(i))
    x = forms(Path("heldout") / str(i), ids)
    s = read(model, x.reshape(-1, 1024), k)[0]
    y = outcomes(
        np.stack([s[r].argmax(1).reshape(-1, 2, 4) for r in HEADS]),
        np.stack([margins(s[r]) for r in HEADS]),
    )
    from passive_data import block

    mask = np.array(block(i)[3])[ids[::2] // 2] == "single"
    assert mask.sum() == 8
    return features(model, k), y, mask


def design_rule(f, mode, j):
    a = f[mode]
    if mode == "margin":
        return a[:, 1 - j % 2]
    return a[:, [1, 0]].reshape(len(a), -1) if j % 2 else a[:, 1]


def train(rows, cv=False):
    f = {k: np.vstack([a[k] for a, _, _ in rows]) for k in rows[0][0]}
    y = np.vstack([a for _, a, _ in rows]).astype(float)
    weights = {}
    for j in range(4):
        x = design_rule(f, "full", j)
        if j:
            for c in (1, 2):
                weights[f"{j}.{c}"] = logit(x, y[:, j, c])
        if cv:
            continue
        for c in (0, 3, 4, 5, 6, 7, 8):
            weights[f"{j}.{c}"] = logit(x, y[:, j, c])
        for mode in ["margin", "geometry"]:
            weights[mode + str(j)] = logit(design_rule(f, mode, j), y[:, j, 0])
        if j:
            a = (x - x.mean(0)) / x.std(0).clip(1e-8)
            d = y[:, j, 0] - y[:, 0, 0]
            b = np.linalg.solve(a.T @ a + 10 * np.eye(a.shape[1]), a.T @ d) / x.std(
                0
            ).clip(1e-8)
            weights["delta" + str(j)] = np.r_[d.mean() - x.mean(0) @ b, b]
    return weights


def choose(g, t=0):
    # Require one strict winner, also for ties between alternatives.
    top = g.max(1)
    return np.where((top > t) & ((g == top[:, None]).sum(1) == 1), g.argmax(1), 0)


def scores(w, f, cv=False):
    probs = np.zeros((len(f["full"]), 4, len(TARGETS)))
    comparators = {
        m: np.zeros(probs.shape[:2]) for m in ("margin", "geometry", "delta")
    }
    for j in range(4):
        x = design_rule(f, "full", j)
        for c in range(len(TARGETS)):
            if f"{j}.{c}" in w:
                probs[:, j, c] = predict(x, w[f"{j}.{c}"])
        if cv:
            continue
        for m in ["margin", "geometry"]:
            comparators[m][:, j] = predict(design_rule(f, m, j), w[m + str(j)])
        if j:
            b = w["delta" + str(j)]
            comparators["delta"][:, j] = b[0] + x @ b[1:]
    return probs[:, :, 1] - probs[:, :, 2], probs, comparators


def gains(row, w):
    f, y, mask = row
    g = scores(w, f, True)[0]
    return np.array(
        [
            (y[np.arange(len(g)), choose(g, t), 0][mask].sum() - y[mask, 0, 0].sum())
            / 8
            for t in GRID
        ]
    )


def sizing(rows, cal):
    a = np.stack(
        [gains(r, train(rows[:i] + rows[i + 1 :], True)) for i, r in enumerate(rows)]
    )
    threshold = GRID[max(range(len(GRID)), key=lambda i: (cal[i], a[:, i].mean(), -i))]
    d = a[:, GRID.index(threshold)]
    sd = d.std(ddof=1)
    n = max(36, int(np.ceil((2.8 * sd / 0.03) ** 2)))
    rng = np.random.default_rng(470)
    while True:
        draws = rng.choice(d - d.mean(), (20000, n))
        power = np.mean(0.03 + draws.mean(1) > 1.96 * draws.std(1, ddof=1) / np.sqrt(n))
        if power >= 0.8:
            break
        n += 1
    return threshold, dict(pilot=d, sd=sd, blocks=n, power=power, cv=a.mean(0))


def lock():
    rows = [development(i) for i in range(24)]
    w = train(rows[:18])
    cal = np.stack([gains(row, w) for row in rows[18:]]).mean(0)
    fixed = np.vstack([y[m, :, 0] for _, y, m in rows[18:]]).sum(0)
    threshold, size = sizing(rows[:18], cal)
    print(size, cal, threshold, fixed)
    files = list(REF.glob("*")) + [Path("papers/data/rbf-field/survival/lock.json")]
    for i in range(24):
        files.extend(
            Path("val", str(i), k) for k in ("bank.json", "keys.json", "keys.f32")
        )
        files.extend(Path("heldout", str(i)).glob("*"))
    for i in range(6):
        files.extend(
            Path("work", str(i), k)
            for k in (
                "bank.json",
                "keys.json",
                "keys.f32",
                "returns.json",
                "returns.f32",
            )
        )
    D.mkdir(exist_ok=True)
    save(
        D / "lock.json",
        simple(
            dict(
                base="6276e8b49f5873ce66586380be07dbbe8512811b",
                size=size,
                grid=GRID,
                threshold=threshold,
                cal=cal,
                fixed=fixed,
                transfer=6,
                weights=w,
                inputs={str(f): digest(f) for f in sorted(files)},
            )
        ),
    )


if __name__ == "__main__":
    lock()
