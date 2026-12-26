"""Freeze single-observation outputs before any source or label access."""

import json
import sys
from pathlib import Path

import numpy as np
import torch
from q48_data import digest, save
from q48_model import reference
from q51_freeze import torch_margin, value_rank
from q51_model import schedule
from q52_model import D, Reader, compare, receive, unit


def verify(x, k, w, claims):
    # Euclidean event/slot search, direct order contrasts, independent PyTorch readout.
    X, K = torch.as_tensor(x), torch.as_tensor(k)
    e = torch.cdist(X, K[:, :4].flatten(0, 1)).argmin(1) // 4
    h = K[e, 4:12]

    def dot(v):
        return (X * v).sum(1)

    order = dot(h[:, [0, 2, 5, 7]].mean(1) - h[:, [1, 3, 4, 6]].mean(1))
    W = {k: torch.as_tensor(v) for k, v in w.items()}
    v, t, g, _ = ((X - h.mean(1)) @ W["coef"] + W["intercept"]).T
    prop = order.sign() * v.sign() * t
    a = K[e, 4:].reshape(len(X), 2, 2, 4, 1024)
    dist = ((X[:, None, None, None, :] - a) ** 2).sum(-1).amin((1, 3))
    m = (dist[:, 1] - dist[:, 0]) / 2
    z = torch.stack([t.abs(), v.abs(), order.abs(), m * prop.sign(), m.abs(), g], 1)
    p = torch.sigmoid(((z - W["center"]) / W["spread"]) @ W["cal"] + W["bias"])
    use = (
        (g >= 0.45)
        & (prop.abs() > 1e-10)
        & (v.abs() > 0.12)
        & (order.abs() > 1e-10)
        & (p >= 0.55)
        & (m * prop < 0)
    )
    out = torch.where(use, prop, m).numpy()
    assert np.array_equal(
        claims, np.where(abs(out) > 1e-10, 2 * e.numpy() + (out < 0), -1)
    )
    return out


def raw(root, i):
    return np.fromfile(root / f"pair{i - i % 2}.f32", "<f4").reshape(2, 168, 1024)[
        i % 2
    ]


def predict(z, pools, ref, w):
    k = z[:100].reshape(5, 20, -1)
    x = z[100:158]
    slots, m, conf, value, sw, gate, chance = compare(x, k, w)
    verified = verify(x, k, w, slots["selector"])
    errors = [float(abs(verified - m["selector"]).max())]
    base, shrink = receive(z[158:], k, w)
    e, t = torch_margin(z[158:], k, w["means"], w, True)
    assert np.array_equal(shrink, np.where(abs(t) > 1e-10, 2 * e + (t < 0), -1))
    old = value_rank(ref, x, k)
    new = np.argsort(np.argsort(-value, kind="stable"))
    plans = {}
    for tag, pool in pools.items():
        # No feature or confidence is allowed to depend on other queries.
        j = np.asarray(pool)
        limited = compare(x[j], k, w)
        assert np.array_equal(limited[0]["selector"], slots["selector"][j])
        assert np.array_equal(value_rank(ref, x[j], k).argsort(), old[j].argsort())
        np.testing.assert_allclose(limited[3], value[j], rtol=0, atol=1e-12)
        votes = {**slots, "q48selector": slots["selector"]}
        plans[tag] = {
            a: schedule(
                new if a == "selector" and sw[j].any() else old, s, pool, len(pool) // 2
            )
            for a, s in votes.items()
        }
    return {
        "slots": {a: s.tolist() for a, s in slots.items()},
        "read": {"nearest": base.tolist(), "shrink": shrink.tolist()},
        "margins": {a: v.tolist() for a, v in m.items()},
        "confidence": conf.tolist(),
        "grammar": gate.tolist(),
        "candidateProbability": chance.tolist(),
        "value": value.tolist(),
        "switched": sw.tolist(),
        "ranks": {"old": old.tolist(), "new": new.tolist()},
        "plans": plans,
    }, max(errors)


def run(history, root):
    torch.set_num_threads(1)
    ref = reference(history)
    manifest = json.loads((D / "manifest.json").read_text())
    assert (
        digest(root / "reader.npz")
        == json.loads((D / "fit.json").read_text())["weights"]
    )
    w = Reader(root / "reader.npz").w
    errors = []
    hashes = {}
    for key, (expected, pools) in manifest["blocks"].items():
        i = int(key)
        assert digest(root / f"{i}.json") == expected
        if not i % 2:
            assert json.loads((root / f"pair{i}.json").read_text()) == (
                json.loads((root / f"{i}.json").read_text())
                + json.loads((root / f"{i + 1}.json").read_text())
            )
        z = unit(raw(root, i))
        assert len(np.unique(z, axis=0)) == 168
        out, err = predict(z, pools, ref, w)
        errors.append(err)
        save(root / f"{i}.blind", out)
        hashes[key] = [
            digest(root / f"pair{i - i % 2}.f32"),
            digest(root / f"{i}.blind"),
        ]
    assert max(errors) < 1e-10
    save(
        root / "blind.json",
        {
            "hashes": {
                p: digest(D / p)
                for p in [
                    "protocol.json",
                    "manifest.json",
                    "fit.json",
                    "predicates.txt",
                ]
            },
            "blocks": hashes,
            "views": digest(root / "views.npz"),
            "maxTorchError": max(errors),
            "torch": str(torch.__version__),
        },
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
