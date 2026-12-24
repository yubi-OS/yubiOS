"""Independent CPU reader and frozen, one-message, exploratory reference contrasts."""

import json
import sys
from pathlib import Path

import numpy as np
import torch
from axis_data import FROZEN, OUT, N, digest, encode, rows

EPS = 1e-10
torch.set_num_threads(1)


def unit(t):
    return torch.nn.functional.normalize(t, dim=-1, eps=EPS)


def load_maps(path):
    assert digest(path.read_bytes()) == FROZEN
    with np.load(path) as arrays:
        return {key: torch.from_numpy(arrays[key]) for key in arrays.files}


def inputs(root, i):
    data = (root / f"{i}.f32").read_bytes()
    raw = np.frombuffer(data, dtype="<f4").reshape(5, 54, 1024).astype(float)
    assert np.isfinite(raw).all() and np.linalg.norm(raw, axis=-1).min() > EPS
    x = unit(torch.from_numpy(raw))
    return (
        x[:, :4].reshape(5, 2, 2, 1024),
        x[:, 4:6],
        x[:, 6:22].reshape(5, 2, 2, 2, 2, 1024),
        x[:, 22:].reshape(5, 2, 2, 2, 2, 2, 1024),
    )


def dot(a, b):
    return (a * b).sum(-1)


def project(query, center, axis):
    return dot(query - center, unit(axis))


def choices(query, bank, maps, contexts=None):
    """No gold event, roster order, voice, partner, or row ID is an input."""
    sim = (query @ bank.flatten(0, 2).T).reshape(len(query), len(bank), 2, 2)
    event = sim.amax((2, 3)).argmax(1)
    local = bank[event]
    center = local.mean((1, 2))
    d = query - center
    diff = (local[:, 0] - local[:, 1]).mean(1)
    posterior = torch.softmax(query @ maps["W"] * 6, 1)
    z = d.clone()
    for j in range(4):
        z += ((d @ maps["full_L"][j]) @ maps["full_R"][j]) * posterior[:, j, None]
    cosine = dot(unit(z), unit(diff))
    length = dot(z, unit(diff))
    s = sim[torch.arange(len(event)), event]
    voice = s[:, 0] - s[:, 1]
    margin = s[:, 0].amax(1) - s[:, 1].amax(1)
    imbalance = s.sum(1).diff(dim=1).neg()
    features = torch.column_stack([voice, margin, voice * imbalance, cosine, length])
    offset = dot(posterior, features @ maps["full_coef"].reshape(4, 7).T)
    a, b = maps["full_w"]
    value = a * cosine + b * length - offset
    valid = (diff.norm(dim=1) > 2 * EPS) & (z.norm(dim=1) > EPS) & (cosine.abs() > EPS)
    scores = {
        "full": torch.where(valid, value, 0.0),
        "nearest": margin,
        "neutral": project(query, center, diff),
    }
    if contexts is not None:
        # Both direction slots and both roster orders exist for every candidate.
        # Coordinates are [event, direction, voice, actor-last, dimension].
        ref = contexts[event]
        base = ref.mean((1, 2, 3))
        role, order, pointer = characters(ref.mean(2))
        residual = role - dot(role, unit(order))[:, None] * unit(order)
        for tag, line in [("role", role), ("order", order), ("residual", residual)]:
            scores[tag] = project(query, base, line)

        def product(sign1, sign2):
            return torch.sign(sign1 * sign2) * torch.minimum(sign1.abs(), sign2.abs())

        scores["product"] = product(scores["order"], project(query, base, pointer))
        # Estimate voice via the closer reference centroid. No grammar label.
        means = ref.mean((1, 3))
        chosen = (query[:, None] - means).square().sum(-1).argmin(1)
        cells = ref[torch.arange(len(event)), :, chosen]
        _, order, pointer = characters(cells)
        c = cells.mean((1, 2))
        scores["routedProduct"] = product(project(query, c, order), project(query, c, pointer))
        pair = dot(query[:, None, None, None], ref).amax((2, 3))
        scores["matchedNearest"] = pair[:, 0] - pair[:, 1]
    ids = {k: torch.where(m.abs() <= EPS, -1, 2 * event + (m < 0)) for k, m in scores.items()}
    return ids, scores


def characters(cells):
    # Four Walsh cells in direction-major, actor-position-minor order.
    aa, ab, ba, bb = cells.flatten(1, 2).unbind(1)
    return (aa + ab - ba - bb) / 4, (aa - ab - ba + bb) / 4, (aa - ab + ba - bb) / 4


def freeze(root):
    maps = load_maps(root / "maps.npz")
    manifest = json.loads((OUT / "manifest.json").read_text())
    vectors = []
    votes = {}
    for i in range(N):
        raw = (root / f"{i}.json").read_bytes()
        assert digest(raw) == manifest["texts"][i] and raw == encode(rows(i))
        vectors.append(digest((root / f"{i}.f32").read_bytes()))
        bank, _, context, tests = inputs(root, i)
        rng = np.random.default_rng(49510 + i)
        for name, j in [("former", 0), ("repeat", 1)]:
            x = tests[:, j].reshape(80, -1)
            perm = rng.permutation(80)
            shuffle = rng.permutation(5)
            convention = rng.integers(2, size=(5, 1)) ^ np.arange(2)
            lookup = (2 * shuffle[:, None] + convention).ravel()
            k = bank[shuffle[:, None], convention]
            ref = context[shuffle[:, None], j, convention]
            pred, scores = choices(x[perm], k, maps, ref)
            for key, p in pred.items():
                # Undo the random convention only after inference.
                aligned = np.where(p.numpy() < 0, -1, lookup[p.numpy()])[perm.argsort()]
                votes[f"{i}_{name}_{key}"] = aligned.astype("<i2")
                if key == "full":
                    votes[f"{i}_{name}_margin"] = scores[key].numpy()[perm.argsort()] * (
                        1 - 2 * convention[(p.numpy() // 2)[perm.argsort()], 0]
                    )
    np.savez(root / "calls.npz", **votes)
    lock = {"inputs": vectors, "maps": FROZEN, "calls": digest((root / "calls.npz").read_bytes())}
    (root / "frozen.json").write_bytes(encode(lock))
    return lock


if __name__ == "__main__":
    print(freeze(Path(sys.argv[1]))["calls"])
