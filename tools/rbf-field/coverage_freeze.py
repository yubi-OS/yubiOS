"""Blind coverage replication. No source roles, states, identities or replies in this module."""

import sys
from pathlib import Path

import numpy as np
import torch
from coverage_data import OLD, D, N
from q48_data import digest, save
from q48_model import key_features, load, offer, predict, reference, scores
from q49_model import LOCK, matrix
from q50_freeze import blind, queue, split, vote
from q50_verify import check, tensor
from scipy.special import expit


def balanced(order, slots):
    # Spend one per proposed direction in score order before taking seconds, etc.
    counts = {}
    depth = []
    for i in order:
        s = int(slots[i])
        depth.append(counts.get(s, 0))
        counts[s] = counts.get(s, 0) + 1
    return order[np.argsort(depth, kind="stable")]


def plan(ref, x, k, r, i):
    event, m, _ = blind(x, k, r, 961140 + i)
    slots = {key: vote(event, m[key]) for key in ("gated", "nearest", "product")}
    t = slots["gated"]
    bank = k.reshape(5, 4, -1)
    q = queue(ref, x, bank, t, m["gated"], 500000 + i)
    err, n = check(
        ref,
        x,
        k,
        r,
        {
            **{key: vote(event, z) for key, z in m.items()},
            **{"m_" + key: z for key, z in m.items()},
        },
        q,
        i,
    )
    base, raw = scores(ref, x, bank, LOCK)
    native, features = offer(base, raw)
    slots["native"] = native
    slots["neutral"] = base["nearest"].argmax(1)
    assert all((v >= 0).all() for v in slots.values())
    prob = predict(features, np.array(LOCK["yes"]))
    passive = predict(key_features(bank), np.array(LOCK["passive"]))

    def rank(a):
        return np.argsort(-a, kind="stable")

    order = {
        "value": rank(prob * passive[native]),
        "transport": rank(prob * passive[t] * expit(abs(m["gated"]))),
        "noConfidence": rank(prob * passive[t]),
        "uniform": np.array(q["queues"]["uniform"]),
        "gap": np.array(q["queues"]["gap"]),
    }
    for key in ("transport", "value", "gap", "uniform"):
        assert order[key][:50].tolist() == q["queues"][key]
    order["balancedNative"] = balanced(order["value"], native)
    order["balancedQ50"] = balanced(order["transport"], t)
    order["balancedNearest"] = balanced(order["value"], slots["nearest"])
    order["nearestValue"] = rank(prob * passive[slots["nearest"]])
    return {
        "slots": {key: v.tolist() for key, v in slots.items()},
        "order": {key: v.tolist() for key, v in order.items()},
        "maxError": float(err),
        "tensorArms": n,
        "margin": m["gated"].tolist(),
        "support": prob.tolist(),
        "passive": passive.tolist(),
    }


@torch.inference_mode()
def run(root):
    torch.set_num_threads(1)
    ref = reference(root)
    manifest = load(D / "manifest.json")
    assert (
        digest(OLD / "model.json") == manifest["q50"]
        and digest(OLD.parent / "q48/model.json") == manifest["q48"]
    )
    locked = {}
    plans = []
    norms = []
    for i in range(N):
        assert digest(root / f"{i}.json") == manifest["text"][str(i)]
        f = root / f"{i}.f32"
        locked[str(i)] = digest(f)
        z = matrix(root, i)
        assert z.shape == (306, 1024) and len(np.unique(z, axis=0)) == 306
        norms.extend(np.linalg.norm(np.fromfile(f, "<f4").reshape(306, -1), axis=1))
        k, r = split(z[:100].reshape(5, 20, -1))
        y = z[200:210]
        sim = (y @ k.reshape(20, -1).T).reshape(10, 10, 2).max(2)
        receiver = sim.argmax(1)
        gap = np.sort(sim, axis=1)[:, -1] - np.sort(sim, axis=1)[:, -2]
        assert (gap > 1e-10).all()
        rt = torch.cdist(tensor(y), tensor(k.reshape(20, -1))).reshape(10, 10, 2).amin(2).argmin(1)
        assert rt.tolist() == receiver.tolist()
        entry = {"receiver": receiver.tolist(), "gap": gap.tolist()}
        entry["former"] = plan(ref, z[100:200], k, r, i)
        entry["names"] = plan(ref, np.vstack((z[210:], z[196:200])), k, r, N + i)
        plans.append(entry)
    save(root / "plans.json", plans)
    return {
        "vectors": locked,
        "plans": digest(root / "plans.json"),
        "manifest": digest(D / "manifest.json"),
        "protocol": digest(D / "protocol.json"),
        "norms": [float(min(norms)), float(max(norms))],
        "torch": str(torch.__version__),
        "maxError": max(e[tag]["maxError"] for e in plans for tag in ("former", "names")),
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    save(root / "blind.json", run(root))
