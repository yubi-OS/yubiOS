"""Frozen Q51/Q51b family split. No Q52 observations used in fitting."""

import json
import sys
from pathlib import Path

import numpy as np
import q51_data as orig
import q51b_data as retry
from q48_data import digest, save
from q51b_model import OLD
from q52_model import bank_inputs, compare, scores, unit
from scipy.optimize import minimize


def read(path):
    return json.loads(path.read_text())


def rows(root, i, old, op):
    mod = orig if old else retry
    path = root / "history" if old else root
    z = op(unit(np.fromfile(path / f"{i}.f32", "<f4").reshape(-1, 1024)))
    k = z[:100].reshape(5, 20, -1)
    x = z[100:242]
    _, _, _, ids, y, first, q = mod.block(i)
    labels = np.zeros((142, 4))
    for j in list(range(96)) + list(range(100, 142)):
        row = j if j < 96 else next(t for t in first if q[t][1] == y[j])
        _, _, _, v, last = q[row]
        if 124 <= j < 136:
            last, v = 1 - last, 1 - v
        labels[j] = [1 - 2 * v, 1 - 2 * (last ^ v), -1 if 100 <= j < 124 else 1, 1]
    labels[96:100, 2:] = -1
    target = np.array([ids.index(t) if t in ids else -1 for t in y[:142]])
    return x, k, labels, target


def ridge(x, y, l):
    A = x - x.mean(0)
    w = np.linalg.solve(A.T @ A + l * np.eye(x.shape[1]), A.T @ (y - y.mean(0)))
    return w, y.mean(0) - x.mean(0) @ w


def fit(root, op=lambda x: x):
    xx = []
    yy = []
    for old, n in [(True, 229), (False, 160)]:
        for i in range(n):
            x, k, y, _ = rows(root, i, old, op)
            xx.append(bank_inputs(x, k)["residual"])
            yy.append(y)
    x, y = np.vstack(xx), np.vstack(yy)
    keep = y[:, 2] > 0
    vw, vi = ridge(x[keep], y[keep, :2], 0.01)
    gw, gi = ridge(x, y[:, 2:], 0.1)
    model = {"coef": np.column_stack([vw, gw]), "intercept": np.r_[vi, gi]}
    a = []
    t = []
    for i in range(160, 240):
        x, k, y, truth = rows(root, i, False, op)
        f = bank_inputs(x, k)
        new, features, _ = scores(f, model)
        mask = (truth >= 0) & (y[:, 2] > 0) & (f["event"] == truth // 2) & f["valid"]
        a.append(features[mask])
        t.append((new[mask] * (1 - 2 * (truth[mask] % 2)) > 0).astype(float))
    a, t = np.vstack(a), np.concatenate(t)
    center = a.mean(0) if len(t) else np.zeros(6)
    spread = np.maximum(a.std(0), 1e-8) if len(t) else np.ones(6)
    A = np.column_stack([(a - center) / spread, np.ones(len(a))])

    def loss(b):
        s = A @ b
        score = np.logaddexp(0, s) - s * t
        return score.sum() + b @ b, A.T @ (
            1 / (1 + np.exp(-s.clip(-500, 500))) - t
        ) + 2 * b

    opt = minimize(loss, np.zeros(A.shape[1]), jac=True, method="L-BFGS-B")
    if not opt.success:
        raise ValueError(opt.message)
    model.update(center=center, spread=spread, cal=opt.x[:-1], bias=opt.x[-1])
    return model


def run(root, out):
    for base, path in [(OLD, root / "history"), (OLD.parent / "q51b", root)]:
        for i, h in read(base / "blind.json")["blocks"].items():
            assert digest(path / f"{i}.f32") == h[0]
    assert (
        digest(root / "weights.npy") == read(OLD.parent / "q51b/model.json")["weights"]
    )
    assert (
        digest(root / "means.npy") == read(OLD / "manifest.json")["assets"]["means.npy"]
    )
    w = fit(root)
    receiver = read(OLD / "model.json")["fit"][1]
    w.update(
        q51b=np.load(root / "weights.npy"),
        means=np.load(root / "means.npy"),
        shrink=np.asarray(receiver["shrink"]),
        sentence=np.asarray(receiver["sentence"]),
    )
    np.savez(out / "reader.npz", **w)
    dry = {}
    for i in range(240, 288):
        x, k, _, t = rows(root, i, False, lambda z: z)
        pred, _, _conf, _, sw, *_ = compare(x, k, w)
        for label, sl in [
            ("former", slice(0, 96)),
            ("names", slice(112, 124)),
            ("delegate", slice(100, 112)),
            ("oneway", slice(136, 142)),
        ]:
            use = np.flatnonzero(t[sl] >= 0) + sl.start
            r = dry.setdefault(label, {})
            for key, v in {
                "n": len(use),
                "switch": sw[use].sum(),
                **{a: (p[use] == t[use]).sum() for a, p in pred.items()},
            }.items():
                r[key] = r.get(key, 0) + int(v)
    save(
        out / "fit.json",
        {
            "training": "Q51 and Q51b 0..159, calibration 160..239, dry run 240..287",
            "visible": dry,
            "weights": digest(out / "reader.npz"),
            "prior": digest(OLD.parent / "q51b/blind.json"),
        },
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
