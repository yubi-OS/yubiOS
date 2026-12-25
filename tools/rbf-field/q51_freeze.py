"""Seal one-message Q51 decisions and acquisition schedules before joining EV02."""

import sys
from pathlib import Path

import numpy as np
import torch
from q48_data import digest, save
from q48_model import key_features, load, offer, predict, reference, scores
from q49_model import LOCK, matrix
from q51_model import ARMS, D, features, margin, schedule, slots


def torch_margin(x, k, means, model, receiver):
    """Rebuild both selected margins with Euclidean nearest search on unit keys."""
    x, k, means = [torch.as_tensor(t, dtype=torch.float64) for t in (x, k, means)]

    def dot(a, b):
        return (a * b).sum(-1)

    n = len(x)
    idx = torch.arange(n)
    e = torch.cdist(x, k[:, :4].reshape(-1, 1024)).argmin(1) // 4
    z = k[e, :4].reshape(n, 2, 2, -1)
    v = k[e, 4:].reshape(n, 2, 2, 4, -1)
    a = v[:, :, 0].reshape(n, 8, -1)
    b = v[:, :, 1].reshape(n, 8, -1)[:, torch.arange(8) ^ 1]
    if receiver:
        d = z[:, 0, 1] - z[:, 1, 1]
    else:

        def closest(t):
            return t[idx, ((x[:, None] - t) ** 2).sum(-1).argmin(1)]

        d = closest(a) - closest(b)
    centers = (a + b) * 0.5
    m = dot(x, d)
    h = dot(centers, d[:, None])
    y = x if receiver else x - d * (m / dot(d, d).clamp_min(1e-10))[:, None]
    sim = dot(centers, y[:, None])
    w = torch.softmax(120 * sim, 1)
    f = [d @ means[0], d @ means[1], h[:, 4:].mean(1), dot(z.mean((1, 2)), d)]
    if receiver:
        f.extend([h[:, :4].mean(1), dot(z[:, :, 0].mean(1), d)])
    for j in [0, 1, 2, 4, 6] if receiver else [0, 1, 2, 4]:
        f.append(dot(w, h[:, torch.arange(8) ^ j]))
    if receiver:
        r = torch.softmax(120 * sim.reshape(n, 4, 2).mean(1), 1)
        f.append(dot(r, h.reshape(n, 4, 2).mean(1)))
    key = "shrink" if receiver else "projected"
    offset = torch.stack(f, 1) @ torch.tensor(model[key], dtype=x.dtype)
    if receiver:
        global_b = f[0] * model["sentence"][0]
        offset = global_b + ((w.amax(1) - 0.125) * 2).clamp(0, 1) * (offset - global_b)
    return e.numpy(), (m - offset).numpy()


def value_rank(ref, x, k):
    bank = k[:, :4]
    base, raw = scores(ref, x, bank, LOCK)
    native, f = offer(base, raw)
    support = predict(f, np.array(LOCK["yes"]))
    passive = predict(key_features(bank), np.array(LOCK["passive"]))
    return np.argsort(np.argsort(-support * passive[native], kind="stable"))


def decisions(x, k, means, fit, selected, receiver):
    f = features(x, k, means, receiver)
    m = {a: margin(f, fit, a) for a in ARMS}
    m["uncorrected"] = f["m"]
    e, u = torch_margin(x, k, means, fit, receiver)
    assert np.array_equal(f["event"], e)
    err = float(abs(m[selected] - u).max())
    assert err < 1e-10 and np.array_equal(slots(f, m[selected]), slots(f, u))
    return f, m, err


def policy(rank, old, new, first, seed):
    rng = np.random.default_rng(seed)
    plans = {}
    extras = list(range(96, 100))
    primary = first + extras
    for name, pool, cost in [
        ("primary", primary, 8),
        ("transfer", list(range(100, 112)) + extras, 8),
        ("names", list(range(112, 124)) + extras, 8),
        ("oneway", list(range(136, 142)) + extras, 5),
    ]:
        votes = {"base": old, "new": new}
        if name == "primary":
            fair = old.copy()
            fair[pool] = 2 * (old[pool] // 2) + rng.integers(2, size=len(pool))
            perm = old.copy()
            for e in range(5):
                jj = [j for j in pool if old[j] // 2 == e]
                perm[jj] = rng.permutation(old[jj])
            votes.update(fair=fair, perm=perm)
        choices = {a: schedule(rank, s, pool, cost) for a, s in votes.items()}
        if name == "primary":
            choices["random"] = rng.choice(pool, 8, replace=False).tolist()
        plans[name] = {
            "pool": pool,
            "choices": choices,
            "claims": {a: v[pool].tolist() for a, v in votes.items()},
        }
    # Try alternate wording for the highest ranked checks, charging
    # nonassertions too (their repeated wording is uninformative).
    for budget in (8, 12, 16):
        order = schedule(rank, new, primary, budget)
        for count in (0, 1, 2):
            extra = [124 + first.index(j) if j in first else j for j in order[:count]]
            plans[f"cost{budget}_{count}"] = {
                "rows": order[: budget - 2 * count] + extra,
                "extra": count,
            }
    return plans


def run(root):
    torch.set_num_threads(1)
    ref = reference(root)
    manifest = load(D / "manifest.json")
    for k, h in manifest["assets"].items():
        assert digest(root / k) == h
    assert digest(D / "predicates.txt") == manifest["predicates"]
    spec = load(D / "model.json")
    assert digest(root / "model.json") == digest(D / "model.json")
    means = np.load(root / "means.npy")
    hashes = {}
    errors = []
    ranges = []
    for i in range(spec["N"]):
        h, first = manifest["blocks"][str(i)]
        assert digest(root / f"{i}.json") == h
        z = matrix(root, i)
        assert z.shape == (262, 1024) and np.unique(z, axis=0).shape == z.shape
        raw = np.fromfile(root / f"{i}.f32", "<f4").reshape(z.shape)
        norm = np.linalg.norm(raw, axis=1)
        ranges.extend([float(norm.min()), float(norm.max())])
        k = z[:100].reshape(5, 20, -1)
        x = z[100:242]
        y = z[242:252]
        f, m, err = decisions(x, k, means, spec["fit"][0], spec["proposal"], False)
        g, t, diff = decisions(y, k, means, spec["fit"][1], spec["receiver"], True)
        errors.extend([err, diff])
        a, b = slots(f, m["base"]), slots(f, m[spec["proposal"]])
        rank = value_rank(ref, x, k)
        plans = policy(rank, a, b, first, 510100 + i)
        d = k[:, 1] - k[:, 3]
        t["roster"] = (
            g["m"] - np.sum(z[252:].reshape(5, 2, -1).mean(1) * d, 1)[g["event"]]
        )
        out = {
            "plans": plans,
            "rank": rank.tolist(),
            "events": f["event"].tolist(),
            "m": {key: v.tolist() for key, v in m.items()},
            "read": {key: slots(g, v).tolist() for key, v in t.items()},
            "returnMargins": {key: v.tolist() for key, v in t.items()},
        }
        path = root / f"{i}.blind"
        save(path, out)
        hashes[i] = [digest(root / f"{i}.f32"), digest(path)]
    return {
        "blocks": hashes,
        "normRange": [min(ranges), max(ranges)],
        "torch": str(torch.__version__),
        "maxTorchError": max(errors),
        "model": digest(D / "model.json"),
        "manifest": digest(D / "manifest.json"),
        "protocol": digest(D / "protocol.json"),
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    save(root / "blind.json", run(root))
