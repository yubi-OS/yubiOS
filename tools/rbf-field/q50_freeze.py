"""No truth, pairing or receipt access. Score mixed queries before opening the audit."""

import sys
from pathlib import Path

import numpy as np
from q48_data import digest, save
from q48_model import key_features, offer, propose, reference, scores
from q48_model import predict as logistic
from q49_model import LOCK, matrix, read
from q50_data import D, N
from q50_model import EPS, load, make, predict
from scipy.special import expit, softmax

MODEL = load(D / "model.json")


def split(bank):
    return bank[:, :4].reshape(-1, 2, 2, 1024), bank[:, 4:].reshape(-1, 2, 8, 1024)


def inputs(root, i):
    z = matrix(root, i)
    assert len(z) == 390
    return z[120:], *split(z[:100].reshape(5, 20, -1)), z[100:120].reshape(5, 4, -1)


def vote(e, m):
    return np.where(abs(m) > EPS, 2 * e + (m < 0), -1)


def evaluate(x, k, r):
    e, f, b, d = make(x, k, r)
    m = predict(f, b, d, MODEL)
    return e, m, d


def blind(x, k, r, seed):
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(x))
    inv = np.argsort(order)
    perm = rng.permutation(len(k))
    flip = rng.integers(2, size=len(k))
    slots = (2 * perm[:, None] + (flip[:, None] ^ np.arange(2))).ravel()
    kk = k.reshape(-1, 2, 1024)[slots].reshape(k.shape)
    rr = (
        r.reshape(-1, 2, 2, 4, 1024)
        .swapaxes(1, 2)
        .reshape(-1, 2, 4, 1024)[slots]
        .reshape(-1, 2, 2, 4, 1024)
        .swapaxes(1, 2)
        .reshape(r.shape)
    )
    e, m, _d = evaluate(x[order], kk, rr)
    sg = 1 - 2 * flip[e]
    event = perm[e][inv]
    out = {key: (sg * v)[inv] for key, v in m.items()}
    # Canonical order is used only to store and audit reference-relative coordinates.
    ev, h, diag = evaluate(x, k, r)
    assert np.array_equal(ev, event)
    for key, value in out.items():
        if key != "free":
            np.testing.assert_allclose(h[key], value, atol=1e-9)
            assert np.array_equal(vote(ev, h[key]), vote(event, value))
    solo = evaluate(x[:1], k, r)[1]
    for key in solo:
        np.testing.assert_allclose(solo[key], h[key][:1], atol=1e-9)
    return event, out, diag


def queue(ref, x, k, t, m, seed):
    plan = propose(ref, x, k, LOCK, seed)
    base, raw = scores(ref, x, k, LOCK)
    _, signals = offer(base, raw)
    passive = logistic(key_features(k), np.array(LOCK["passive"]))
    value = logistic(signals, np.array(LOCK["yes"])) * passive[t.clip(0)] * expit(abs(m))
    value[t < 0] = -1
    order = np.argsort(-value, kind="stable")[:50]
    assert (t[order] >= 0).all()
    plan["queues"]["transport"] = order.tolist()
    plan["candidate"] = t.tolist()
    plan["transportValue"] = value.round(10).tolist()
    return plan


def process(x, k, r, ref, A, seed, joint=True):
    ev, m, d = blind(x, k, r, seed)
    k4 = k.reshape(-1, 4, 1024)
    base, raw = scores(ref, x, k4, LOCK)
    out = {key: vote(ev, v) for key, v in m.items()}
    out["q49"] = read(x, k4, raw, A)[0]["full"]
    out["oldNearest"] = base["nearest"].argmax(1)
    out["scalar"] = base["scalar"].argmax(1)
    out["signedOld"] = base["signed"].argmax(1)
    out["admit"] = raw.max((1, 2)) >= LOCK["gate"]
    for key, v in m.items():
        out["m_" + key] = v
    for key in ("router", "uv", "share", "signed", "unit", "matched", "seven", "varianceError"):
        out["d_" + key] = d[key]
    if joint:
        prior = softmax(32 * raw.reshape(len(x), -1, 4).max(2), axis=1)
        p = expit(
            np.column_stack(
                [
                    evaluate(x, k[j : j + 1], r[j : j + 1])[1][MODEL["candidate"]]
                    for j in range(len(k))
                ]
            )
        )
        mass = prior[:, :, None] * np.stack([p, 1 - p], -1)
        out["mass"] = mass
        out["residual"] = np.array(
            [abs(mass.sum(-1) - prior).max(), abs(mass.sum((1, 2)) - 1).max()]
        )
        out["joint"] = mass.reshape(len(x), -1).argmax(1)
    return out


def run(root):
    ref = reference(root)
    A = dict(np.load(root / "maps.npz"))
    h = load(D / "manifest.json")["text"]
    files = {}
    for name in [*h, "bridge", "extra"]:
        f = root / (name + ".json")
        if name in h:
            assert digest(f) == h[name]
        assert len(load(f)) == len(matrix(root, name))
        files[name] = digest(root / (name + ".f32"))
    arrays = {}
    plans = []
    for i in range(N):
        x, k, r, spare = inputs(root, i)
        out = process(x, k, r, ref, A, 5000 + i)
        for j in range(5):
            b = k.copy()
            b[j] = spare[j].reshape(2, 2, 1024)
            out["removed" + str(j)] = (x[:100] @ b.reshape(-1, 1024).T).max(1) >= LOCK["gate"]
        for key, v in out.items():
            arrays[str(i) + "_" + key] = v
        tag = MODEL["candidate"]
        plans.append(
            queue(
                ref, x[:100], k.reshape(5, 4, -1), out[tag][:100], out["m_" + tag][:100], 500000 + i
            )
        )
    prose = []
    for i, z in enumerate(matrix(root, "prose").reshape(-1, 21, 1024)):
        ev, m, _ = blind(z[:1], *split(z[None, 1:]), 5100 + i)
        prose.append({key: int(vote(ev, v)[0]) for key, v in m.items()})
    z = matrix(root, "bridge")
    k = z[:288].reshape(-1, 2, 2, 1024)
    r = matrix(root, "extra").reshape(-1, 2, 8, 1024)
    out = process(z[288:], k, r, ref, A, 5300, False)
    for key in ("oldNearest", "gated", "nearest", "product", "q49", "scalar"):
        arrays["bridge_" + key] = out[key]
    np.savez_compressed(root / "votes.npz", **arrays)
    save(root / "queues.json", plans)
    save(root / "prose_votes.json", prose)
    return {
        "inputs": files,
        "frozen": {
            name: digest(root / name)
            for name in (
                "voice.npz",
                "maps.npz",
                "bridge.json",
                "extra.json",
                "votes.npz",
                "queues.json",
                "prose_votes.json",
            )
        },
        "model": digest(D / "model.json"),
        "manifest": digest(D / "manifest.json"),
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    save(root / "frozen.json", run(root))
