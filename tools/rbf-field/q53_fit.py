"""SICK-only fit and component folds for Q53. Label-free connectivity uses sentence IDs."""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from q53_data import D, rows, save, sha, vectors
from q53_model import ARMS, design, features, forward, standard
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp, softmax
from torch import nn


def norm(s):
    return " ".join(s.casefold().split())


def partition(pairs):
    # A sentence in either role links the corresponding rows.
    parent = {}

    def find(k):
        parent.setdefault(k, k)
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for p, h in pairs:
        a, b = find(norm(p)), find(norm(h))
        parent[max(a, b)] = min(a, b)
    idx = [find(norm(p)) for p, h in pairs]
    sizes = Counter(idx)
    parts = np.zeros(5, int)
    group = {}
    for component, m in sorted(sizes.items(), key=lambda x: (-x[1], x[0])):
        i = int(parts.argmin())
        group[component] = i
        parts[i] += m
    return np.array([group[k] for k in idx]), np.unique(idx, return_inverse=True)[1]


def featurize(pairs, vec):
    p, h = zip(*pairs, strict=True)
    return features(p, h, np.stack([vec[s] for s in p]), np.stack([vec[s] for s in h]))


def slice_rows(f, idx):
    return {k: x[idx] for k, x in f.items()}


def choose_cut(p, y):
    score = p.max(1)
    ix = np.argsort(-score, kind="stable")
    n = np.arange(1, len(y) + 1)
    valid = (
        (np.cumsum(p.argmax(1)[ix] == y[ix]) >= 0.9 * n)
        & (n >= 30)
        & np.r_[score[ix][:-1] > score[ix][1:], True]
    )
    return float(score[ix[valid][-1]]) if valid.any() else 1.01


def fit(f, y, sim, train, cal, arm):
    torch.manual_seed(53001 + ARMS.index(arm))
    z, t = design(f, arm)
    params = {}

    def scale(x, k):
        if x is None:
            return torch.empty((len(y), 0))
        mu = params[k + "m"] = x[train].mean(0)
        sd = params[k + "s"] = x[train].std(0).clip(1e-6)
        return torch.from_numpy(standard(x, mu, sd))

    Z, T = scale(z, "z"), scale(t, "t")
    projection = nn.Linear(Z.shape[1], 24) if z is not None else None
    net = nn.Sequential(
        nn.Linear(T.shape[1] + (24 if projection else 0), 40),
        nn.Tanh(),
        nn.Linear(40, 4),
    )

    def predict(idx, train_mode):
        extra = T[idx]
        if projection:
            latent = torch.tanh(
                projection(nn.functional.dropout(Z[idx], 0.35, training=train_mode))
            )
            extra = torch.cat(
                [nn.functional.dropout(latent, 0.35, training=train_mode), extra], dim=1
            )
        return net(extra)

    batches = torch.tensor(train)
    labels = torch.tensor(y, dtype=torch.long)
    targets = torch.tensor(sim - 3, dtype=torch.float32)
    groups = [{"params": net.parameters(), "lr": 0.004}]
    if projection:
        groups.append({"params": projection.parameters(), "lr": 0.0006})
    opt = torch.optim.AdamW(groups, weight_decay=0.025)
    for _ in range(16):
        for idx in batches[torch.randperm(len(batches))].split(192):
            a = predict(idx, True)
            loss = nn.functional.cross_entropy(
                a[:, :3], labels[idx]
            ) + 0.28 * nn.functional.mse_loss(a[:, 3], targets[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()

    def export(op, key):
        params["w" + key] = op.weight.detach().numpy().T.copy()
        params["b" + key] = op.bias.detach().numpy().copy()

    if projection:
        export(projection, "z")
    export(net[0], "1")
    export(net[2], "2")
    raw = forward(slice_rows(f, cal), params, arm)
    err = float(abs(raw - predict(cal, False).detach().numpy()).max())
    assert err < 1e-4

    def nll(temp):
        a = raw[:, :3] / temp
        return np.mean(logsumexp(a, axis=1) - a[np.arange(len(a)), y[cal]])

    temp = float(minimize_scalar(nll, bounds=(0.3, 8), method="bounded").x)
    p = softmax(raw[:, :3] / temp, axis=1)
    cut = choose_cut(p, y[cal])
    params.update(temperature=np.array(temp), cut=np.array(cut))
    return params, {
        "maxTorchError": err,
        "trialN": len(cal),
        "trialCorrect": int((p.argmax(1) == y[cal]).sum()),
        "temperature": temp,
        "cut": cut,
        "selected": int((p.max(1) >= cut).sum()),
    }


def panels(data):
    pairs = {k: [(p, h) for _, p, h, *_ in v] for k, v in data.items()}
    split, components = partition(pairs["train"] + pairs["trial"] + pairs["sick"])
    return pairs, split, components


def read_model(root, fold, arm):
    with np.load(root / f"model{fold}.npz", allow_pickle=False) as z:
        return {k.split("/")[1]: z[k] for k in z.files if k.startswith(arm + "/")}


def run(root):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data = rows(root)
    assert sha(root / "inventory.json") == sha(D / "inventory.json")
    pairs, folds, components = panels(data)
    dev = data["train"] + data["trial"]
    n, m = len(data["train"]), len(dev)
    y = np.array([r[3] for r in dev])
    sim = np.array([r[4] for r in dev])
    f = featurize(pairs["train"] + pairs["trial"], vectors(root, "s"))
    result = {
        "training": n,
        "calibration": m - n,
        "components": len(set(components)),
        "torch": str(torch.__version__),
        "numpy": np.__version__,
        "fits": {},
    }
    for fold in [-1, 0, 1, 2, 3, 4]:
        train = np.flatnonzero(folds[:n] != fold)
        cal = n + np.flatnonzero(folds[n:m] != fold)
        test = (
            np.arange(m, len(folds))
            if fold < 0
            else m + np.flatnonzero(folds[m:] == fold)
        )
        if fold >= 0:
            assert not set(components[test]) & set(components[np.r_[train, cal]])
        arrays = {}
        stats = {"train": len(train), "trial": len(cal), "test": len(test)}
        for arm in ARMS:
            w, stats[arm] = fit(f, y, sim, train, cal, arm)
            for key, value in w.items():
                arrays[f"{arm}/{key}"] = value
        np.savez(root / f"model{fold}.npz", **arrays)
        stats["weights"] = sha(root / f"model{fold}.npz")
        result["fits"][fold] = stats
        print("fold", fold, len(train), len(test), stats["hybrid"], flush=True)
        save(root / "fit.json", result)
    if sum(result["fits"][i]["test"] for i in range(5)) != len(data["sick"]):
        raise ValueError("incomplete predictions")
    np.savez(root / "hybrid.npz", **read_model(root, -1, "hybrid"))
    result["standalone"] = sha(root / "hybrid.npz")
    save(root / "fit.json", result)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
