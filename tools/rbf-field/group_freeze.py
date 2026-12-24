"""Freeze scalar fits, full primary attention and proposals. No held-out scoring."""

import json, sys, hashlib
from pathlib import Path
import numpy as np
from group_attention import Reader, MODES, VIEWS, CHANNELS, decode, read
from group_bank import TEST, data, sources, archive
from group_math import unit
from review_bank import record


def save(p, x):
    p.write_text(
        json.dumps(x, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
    )


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def dense(w):
    text = json.loads((w / "strings.json").read_text())
    unique = list(
        dict.fromkeys(t for k in ["Q39E", "bridge"] for t in text[k] if t.strip())
    )
    vectors = archive(w, "dense", unique)
    table = dict(zip(unique, vectors, strict=True))
    return text, {
        k: np.stack([table[t] if t.strip() else np.zeros(1024) for t in text[k]])
        for k in ["Q39E", "bridge"]
    }


def run(w, d):
    d.mkdir(parents=True, exist_ok=True)
    T, X, B, Y = data(w)
    assert X.shape == (2, 12, 4, 1024)
    x = X.reshape(-1, 1024)
    r = Reader(T)
    plain = Reader(T, True)
    manifest = dict(
        channels=CHANNELS,
        views=VIEWS,
        scale=r.mem.scale,
        banks={k: record(w / (k + ".json"), True) for k in [*sources(), "dense"]},
        provenance={
            name: digest(w / name)
            for name in ["strings.json", "slots.npy", "permutation.json"]
        },
        fit={
            k: dict(weights=m.theta.tolist(), bias=m.beta, loss=m.loss)
            for k, m in [("relative", r), ("plain", plain)]
        },
    )
    save(d / "fit.json", manifest)
    features = r.mem.features(x, B)
    ledger = {}
    for mode in MODES:
        model = plain if mode == "plain" else r
        logits = model.logits(x, B, mode, features)
        ids, v, mass = decode(logits, mode)
        ledger[mode] = dict(
            eventRole=ids.tolist(), voice=v.tolist(), mass=mass.tolist()
        )
        if mode == "relative":
            save(d / "logits.json", logits.round(10).tolist())
            # Test physically reordering events, reversing local frames together,
            # and receiving rows alone rather than looking at their partners.
            perm = np.random.default_rng(342).permutation(len(B))
            np.testing.assert_allclose(r.logits(x, B[perm]), logits[:, perm], atol=1e-9)
            for j in [0, 31, 49, 94]:
                np.testing.assert_allclose(
                    r.logits(x[j : j + 1], B), logits[j : j + 1], atol=1e-9
                )
            p = np.arange(4) ^ 2
            np.testing.assert_allclose(r.logits(x, B[:, p]), logits[:, :, p], atol=1e-9)
    y = read(r, x, B, TEST)
    save(d / "proposals.json", y)
    # The pre-encoded finite language is addressed by emitted string only.
    returns = dict(zip(sources()["receipt"], Y.reshape(-1, 1024), strict=True))
    if any(z["text"] not in returns for z in y):
        raise ValueError("outside return bank")
    _, direct = dense(w)
    paths = {"relative": np.stack([returns[z["text"]] for z in y]), **direct}
    for name, rows in paths.items():
        valid = np.linalg.norm(rows, axis=1) > 0
        out = np.full(len(rows), -1)
        if valid.any():
            out[valid] = decode(r.logits(rows[valid], B), "relative")[0]
        ledger[name + "Return"] = dict(
            eventRole=out.tolist(), coverage=int(valid.sum())
        )
    save(d / "ledger.json", ledger)
    save(d / "generation.json", json.loads((w / "strings.json").read_text()))
    save(d / "slot-control.json", json.loads((w / "permutation.json").read_text()))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
