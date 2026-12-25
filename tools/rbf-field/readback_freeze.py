"""Blind purchase plans and one-message return readers. No outcome or receipt access."""

import sys
from pathlib import Path

import numpy as np
import torch
from coverage_freeze import matrix, plan, reference, split, tensor
from q48_data import digest, save
from q48_model import factor, load
from readback_data import OLD, D, N

EPS = 1e-10


def select(a):
    order = np.argsort(a, axis=1)
    gap = np.take_along_axis(a, order[:, -2:], axis=1)
    return np.where(gap[:, 1] - gap[:, 0] > EPS, order[:, -1], -1)


def scores(ref, x, k, lexical, wrapped, anchors):
    # x contains one or many messages of one form. No target or opposite row is needed.
    def gram(bank):
        return (x @ bank.reshape(20, -1).T).reshape(len(x), 10, 2)

    g = gram(k)
    weight = factor(k, ref.pole, ref.Q).reshape(10, 2)
    control = anchors.reshape(5, 2, -1).mean(1)
    bias = np.einsum("ed,esd->es", control, k.reshape(5, 2, 2, -1)[:, :, 1]).ravel()
    return {
        "nearest": g.max(2),
        "passive": g[:, :, 1],
        "active": g[:, :, 0],
        "mean": g.mean(2),
        "scalar": ((g - 1) * weight).max(2),
        "wrapper": gram(wrapped).max(2),
        "lexical": gram(lexical).max(2),
        "centered": g[:, :, 1] - bias,
        "voiceCosines": g,
    }


def one(ref, z, i):
    k, r = split(z[:100].reshape(5, 20, -1))
    x = z[100:200]
    d = plan(ref, x, k, r, 20000 + i)
    # Independent nearest factorial lookup and round-robin from per-slot buckets.
    bank = tensor(k)
    ev = (tensor(x) @ bank.flatten(0, 2).T).reshape(100, 5, 4).amax(2).argmax(1)
    sim = torch.einsum("nd,nfkd->nfk", tensor(x), tensor(r)[ev])
    t = ev * 2 + sim.reshape(100, 2, 2, 4).amax((1, 3)).argmax(1)
    assert t.tolist() == d["slots"]["nearest"]
    buckets = [[] for _ in range(10)]
    for j in d["order"]["value"]:
        buckets[int(t[j])].append(j)
    rank = np.argsort(d["order"]["value"])
    interleaved = []
    for depth in range(max(map(len, buckets))):
        interleaved.extend(
            sorted((b[depth] for b in buckets if len(b) > depth), key=rank.__getitem__)
        )
    assert interleaved == d["order"]["balancedNearest"]
    neutral = k.reshape(10, 2, -1)
    other = z[230:250], z[250:270], z[270:280]
    allscores = scores(ref, z[200:210], neutral, *other)
    # For symmetric centering hold event fixed, subtract offsets only inside the retrieved pair.
    e = allscores["nearest"].reshape(10, 5, 2).max(-1).argmax(1)
    center = allscores["centered"]
    allscores["centered"] = np.where(np.arange(10) // 2 == e[:, None], center, -2.0)
    for key, offset in (("activeText", 210), ("dualText", 220)):
        allscores[key] = scores(ref, z[offset : offset + 10], neutral, *other)["nearest"]
    g = allscores.pop("voiceCosines")
    outputs = {key: select(v) for key, v in allscores.items()}
    # Torch distance implementation, independent of the dot-product ranks.
    for key, start, b in [
        ("nearest", 200, neutral),
        ("wrapper", 200, other[1]),
        ("lexical", 200, other[0]),
        ("activeText", 210, neutral),
        ("dualText", 220, neutral),
    ]:
        rows = tensor(z[start : start + 10])
        dists = torch.cdist(rows, tensor(b.reshape(20, -1))).reshape(10, 10, 2)
        assert dists.amin(2).argmin(1).tolist() == outputs[key].tolist()
        if key == "nearest":
            for v, tag in enumerate(("active", "passive")):
                assert dists[:, :, v].argmin(1).tolist() == outputs[tag].tolist()
    # Reverse slot order and permute the messages to test isolated role decisions.
    perm = np.random.default_rng(62450 + i).permutation(10)
    swap = np.arange(10) ^ 1
    alt = scores(
        ref,
        z[200:210][perm],
        neutral[swap],
        *(a.reshape(10, -1)[swap].reshape(a.shape) for a in other),
    )
    for key in alt:
        if key == "voiceCosines":
            continue
        target = allscores[key] if key != "centered" else center
        np.testing.assert_allclose(alt[key], target[perm][:, swap], atol=1e-11, rtol=0)
    return {
        "plan": d,
        "returns": {key: v.tolist() for key, v in outputs.items()},
        "cosines": g.tolist(),
        "scores": {key: v.tolist() for key, v in allscores.items()},
    }


@torch.inference_mode()
def run(root):
    torch.set_num_threads(1)
    meta = load(D / "manifest.json")
    assert (
        digest(OLD / "model.json") == meta["q50"]
        and digest(OLD.parent / "q48/model.json") == meta["q48"]
    )
    ref = reference(root)
    hashes = {}
    rows = []
    for i in range(N):
        assert digest(root / f"{i}.json") == meta["text"][str(i)]
        z = matrix(root, i)
        assert z.shape == (280, 1024) and len(np.unique(z, axis=0)) == 280
        hashes[str(i)] = digest(root / f"{i}.f32")
        rows.append(one(ref, z, i))
    save(root / "plans.json", rows)
    return {
        "vectors": hashes,
        "protocol": digest(D / "protocol.json"),
        "manifest": digest(D / "manifest.json"),
        "plans": digest(root / "plans.json"),
        "torch": str(torch.__version__),
        "maxError": max(a["plan"]["maxError"] for a in rows),
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    save(root / "blind.json", run(root))
