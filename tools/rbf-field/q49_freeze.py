"""Q49 isolated votes and purchase orders. No receipts or evaluation labels."""

import sys
from pathlib import Path

import numpy as np
from q48_data import digest, save
from q48_model import key_features, load, offer, predict, propose, reference, scores
from q49_data import TEST, D
from q49_model import EPS, LOCK, matrix, read, test_inputs


def material(root):
    out = {}
    for name, h in load(D / "manifest.json")["texts"].items():
        if digest(root / (name + ".json")) != h:
            raise ValueError("text drift")
        a = matrix(root, name)
        assert len(a) == len(load(root / (name + ".json")))
        out[name] = digest(root / (name + ".f32"))
    return out


def isolated(ref, A, x, k):
    base, raw = scores(ref, x, k, LOCK)
    winners, margins, info = read(x, k, raw, A)
    for name, s in base.items():
        top = s.argmax(1)
        gap = np.diff(np.sort(s, axis=1)[:, -2:], axis=1).ravel()
        winners[name] = np.where(gap > EPS, top, -1)
    return winners, margins, info, base, raw


def queue(ref, A, x, k, seed):
    plan = propose(ref, x, k, LOCK, seed)
    v, m, _, base, raw = isolated(ref, A, x, k)
    _, signals = offer(base, raw)
    # Reuse the Q48 native support forecast as a ranking proxy only.
    # A tie cannot be emitted. Treat an unresolved proposal as ineligible.
    t = v["full"]
    passive = predict(key_features(k), np.asarray(LOCK["passive"]))
    value = predict(signals, np.asarray(LOCK["yes"])) * passive[t.clip(0)]
    value *= (1 + np.tanh(abs(m["full"]))) / 2
    value[t < 0] = -1
    order = np.argsort(-value, kind="stable")[:50]
    assert (t[order] >= 0).all()
    plan["queues"]["transport"] = order.tolist()
    plan["candidate"] = t.tolist()
    plan["transportValue"] = value.round(10).tolist()
    return plan


def predict_all(root):
    ref = reference(root)
    A = dict(np.load(root / "maps.npz"))
    out = {
        "inputs": material(root),
        "maps": digest(root / "maps.npz"),
        "fit": load(root / "fit.json"),
    }
    arrays, plans = {}, []
    for i in TEST:
        x, b, m, k, spare, _ = test_inputs(root, i)
        rng = np.random.default_rng(49900 + i)
        # Randomize event order, slot convention and query order independently.
        for panel, z in [("a", x), ("b", b), ("m", m)]:
            perm = rng.permutation(len(z))
            inv = np.argsort(perm)
            e = rng.permutation(len(k))
            flip = rng.integers(2, size=len(e))
            mapping = (2 * e[:, None] + (flip[:, None] ^ [0, 1])).ravel()
            bank = k.reshape(10, 2, 1024)[mapping].reshape(k.shape)
            v, h, info, _base, raw = isolated(ref, A, z[perm], bank)
            loc = 2 * raw.reshape(len(z), 5, 4).max(2).argmax(1)
            for name, w in v.items():
                arrays[f"{i}{panel}_{name}"] = np.where(w < 0, -1, mapping[w])[inv].astype("i2")
            for name, w in h.items():
                arrays[f"{i}{panel}_margin_{name}"] = (w * (1 - 2 * flip[loc // 2]))[inv]
            arrays[f"{i}{panel}_grammar"] = info["prob"][inv]
            arrays[f"{i}{panel}_admit"] = raw.max((1, 2))[inv] >= LOCK["gate"]
            # No gold IDs in inference. Test isolation, permutation and reversal.
            solo = isolated(ref, A, z[[0]], k)[0]
            for name in v:
                assert solo[name][0] == arrays[f"{i}{panel}_{name}"][0], name
        for j in range(5):
            bank = k.copy()
            bank[j] = spare[j]
            arrays[f"{i}deleted{j}"] = (x @ bank.reshape(-1, 1024).T).max(1) >= LOCK["gate"]
        plans.append(queue(ref, A, x, k, 490000 + i))
    prose = matrix(root, "prose").reshape(-1, 5, 1024)
    # Each prose example has one two-direction bank. Mix slot order before prediction.
    prose_votes = []
    for j, row in enumerate(prose):
        bank = row[1:].reshape(2, 2, 1024)[np.arange(2) ^ (j % 2)]
        v = isolated(ref, A, row[:1], bank.reshape(1, 4, 1024))[0]
        prose_votes.append({n: int(a[0] ^ (j % 2)) if a[0] >= 0 else -1 for n, a in v.items()})
    keys = matrix(root, "bridge")
    v = isolated(ref, A, keys[288:], keys[:288].reshape(-1, 4, 1024))[0]
    for n, a in v.items():
        arrays["bridge_" + n] = a.astype("i2")
    np.savez_compressed(root / "votes.npz", **arrays)
    save(root / "queues.json", plans)
    save(root / "prose_votes.json", prose_votes)
    out["frozen"] = {f: digest(root / f) for f in ("votes.npz", "queues.json", "prose_votes.json")}
    return out


if __name__ == "__main__":
    root = Path(sys.argv[1])
    save(root / "lock.json", predict_all(root))
