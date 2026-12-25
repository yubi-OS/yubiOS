"""Run before source join. Accept numeric rank pools and embeddings only."""

import sys
from pathlib import Path

import numpy as np
import torch
from q48_data import digest, save
from q48_model import load, reference
from q49_model import matrix
from q51_freeze import decisions, policy, value_rank
from q51_model import schedule, slots
from q51b_model import OLD, D, factors, torch_check


def score(z, first, ref, means, fit, weights, seed):
    k = z[:100].reshape(5, 20, -1)
    x = np.vstack([z[100:242], z[262:266]])
    f, m, diff = decisions(x, k, means, fit[0], "projected", False)
    g, t, err = decisions(z[242:252], k, means, fit[1], "shrink", True)
    extra, axes = factors(x, k, f["event"], weights)
    check = torch_check(x, k, f["event"], weights, extra["factor"])
    m.update(extra)
    rank = value_rank(ref, x, k)
    # Isolated one-way panel. No other queries or counterpart rows in this call.
    ix = np.r_[136:142, 96:100]
    isolated, _, _ = decisions(x[ix], k, means, fit[0], "projected", False)
    one, _ = factors(x[ix], k, isolated["event"], weights)
    assert np.array_equal(slots(isolated, one["factor"]), slots(f, m["factor"])[ix])
    assert np.array_equal(rank[ix].argsort(), value_rank(ref, x[ix], k).argsort())
    assert f["valid"].all() and g["valid"].all()
    plans = policy(rank, slots(f, m["base"]), slots(f, m["factor"]), first, seed)
    for name, p in plans.items():
        if name.startswith("cost"):
            # Distinct, charged reformulations for ALL four controls.
            for j in range(len(p["rows"]) - p["extra"], len(p["rows"])):
                if p["rows"][j] in range(96, 100):
                    p["rows"][j] += 46
            assert len(set(p["rows"])) == len(p["rows"])
            continue
        for arm in ["direct", "projected", "rawVoice", "subjectOnly"]:
            s = slots(f, m[arm])
            p["claims"][arm] = s[p["pool"]].tolist()
            p["choices"][arm] = schedule(rank, s, p["pool"], len(p["pool"]) // 2)
    return {
        "plans": plans,
        "rank": rank.tolist(),
        "events": f["event"].tolist(),
        "axes": axes.tolist(),
        "m": {a: v.tolist() for a, v in m.items()},
        "returnMargins": {a: v.tolist() for a, v in t.items()},
        "read": {a: slots(g, v).tolist() for a, v in t.items()},
    }, max(diff, err, check)


def run(root):
    torch.set_num_threads(1)
    ref = reference(root)
    manifest = load(D / "manifest.json")
    spec = load(D / "model.json")
    assert digest(root / "weights.npy") == spec["weights"]
    assert digest(OLD / "model.json") == spec["receiverFit"]
    assert (
        digest(root / "means.npy") == load(OLD / "manifest.json")["assets"]["means.npy"]
    )
    w = np.load(root / "weights.npy")
    means = np.load(root / "means.npy")
    fit = load(OLD / "model.json")["fit"]
    hashes = {}
    errors = []
    for i, (h, first) in manifest["blocks"].items():
        assert digest(root / f"{i}.json") == h
        z = matrix(root, i)
        assert z.shape == (266, 1024) and len(np.unique(z, axis=0)) == 266
        out, err = score(z, first, ref, means, fit, w, 515100 + int(i))
        errors.append(err)
        path = root / f"{i}.blind"
        save(path, out)
        hashes[i] = [digest(root / f"{i}.f32"), digest(path)]
    assert max(errors) < 1e-10
    save(
        root / "blind.json",
        {
            "blocks": hashes,
            "torch": str(torch.__version__),
            "maxTorchError": max(errors),
            "hashes": {
                f: digest(D / f)
                for f in [
                    "model.json",
                    "protocol.json",
                    "manifest.json",
                    "predicates.txt",
                ]
            },
        },
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
