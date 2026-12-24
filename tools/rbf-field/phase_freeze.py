"""Pin inputs, fit once and write offers before target joins. No online service."""

import json
import sys
from pathlib import Path
import numpy as np
from scipy.special import softmax
from group_attention import Reader, read, decode, VIEWS
from group_bank import TEST, training, sources, archive
from group_transfer import CASES, sources as grid
from group_freeze import save, digest, dense
from group_math import trace, field
from group_trace import chart, stability
from phase_reader import PhaseReader, MODES, orbit, reciprocal
from phase_math import power, channels, characters, mixed
from vector_codec import encode, decode as unpack

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/phase"
OLD = ROOT.parent / "symmetry"
BASE = ("mean", "nearest", "relative")


def verify(w):
    for row in (ROOT / "INPUTS").read_text().splitlines():
        h, name = row.split()
        if digest(w / Path(name).name) != h:
            raise ValueError("archive mismatch " + name)


def panels(w):
    first = sources()
    yield "short", TEST, archive(w, "held", first["held"]), archive(
        w, "bank", first["bank"]
    ), first["receipt"], archive(w, "receipt", first["receipt"])
    ss = grid()

    def stack(k):
        return np.vstack([archive(w, k + i, ss[k + i]) for i in "ab"])

    yield "full", CASES, archive(w, "probe", ss["probe"]), stack("grid"), ss[
        "senta"
    ] + ss["sentb"], stack("sent")


def stages(m, old, x, bank):
    # Only diagnostics group queries into quartets.
    views = old.mem.views(x)
    state = {k: trace(v) for k, v in zip(VIEWS[:-1], views, strict=True)}
    state["occupancy"] = trace(views[2] ** 2)
    info = chart(old.mem.ref, x, state)
    y = reciprocal(x, m.pole, m.Q)
    state["inverse"] = trace(y)
    check = reciprocal(y, m.pole, m.Q)
    np.testing.assert_allclose(check, x, atol=1e-12)
    radialError = float(np.max(np.linalg.norm(check - x, axis=1)))
    invKeys = reciprocal(old.mem.ref, m.pole, m.Q)
    mass, growth = field(y, invKeys)
    occ = mass.reshape(len(x), -1, 4).sum(2)
    np.testing.assert_allclose(occ.sum(1), 1, atol=1e-12)
    state["inverseOccupancy"] = trace(occ)
    audits = {}
    for name, s in zip(
        ["direct", "reciprocal"], orbit(x, bank, m.pole, m.Q), strict=True
    ):
        for depth in range(3):
            k = f"{name}{depth}"
            flip = s[..., [2, 3, 0, 1]]
            np.testing.assert_allclose(mixed(s), 4 * characters(s)[..., 3], atol=1e-12)
            p = power(s)
            err = np.max(np.abs(p - power(flip)), axis=-1)
            if np.max(err) > 1e-12:
                raise ValueError("broken power symmetry")
            z = channels(s)
            audits[k] = dict(
                collisions=int((err <= 1e-12).sum()),
                maxDiff=float(err.max()),
                roleNonzero=int((abs(z[..., 1]) > 1e-10).sum()),
                productNonzero=int((abs(z[..., 2]) > 1e-10).sum()),
            )
            state[k + "Power"] = trace(p)
            state[k + "Role"] = trace(z[..., 1])
            state[k + "Product"] = trace(z[..., 2])
            s = s * s
    return dict(
        stages=state,
        chart=info,
        stability=stability(old.mem, views[1]),
        inversePositive=int((growth > 0).sum()),
        radialError=radialError,
        checks=audits,
    )


def predict(m, old, x, b, cases, texts, returns):
    mapping = dict(zip(texts, returns, strict=True))
    design = m.describe(x, b)
    ledger = {}
    stats = stages(m, old, x, b)
    for mode in (*BASE, *MODES):
        reader = old if mode in BASE else m
        log = (
            reader.logits(x, b, mode) if mode in BASE else m.logits(x, b, mode, design)
        )
        ids, voice, mass = decode(log, mode)
        # Precompute the fallback for deletion of the winning event, without truth.
        masked = log.copy()
        masked[np.arange(len(x)), np.maximum(ids, 0) // 2] = -np.inf
        fallback = decode(masked, mode)[0]
        proposals = read(reader, x, b, cases, mode)
        valid = ids >= 0
        rows = []
        for i, p in enumerate(proposals):
            if p["verified"] or p["text"] != (
                texts[2 * ids[i] + voice[i]] if valid[i] else None
            ):
                raise ValueError("receipt mismatch")
            if valid[i]:
                rows.append(mapping[p["text"]])
        after = np.full(len(x), -1)
        if rows:
            after[valid] = decode(reader.logits(np.stack(rows), b, mode), mode)[0]
        ledger[mode] = dict(
            ids=ids.tolist(),
            voice=voice.tolist(),
            after=after.tolist(),
            fallback=fallback.tolist(),
        )
        if mode == "phase":
            ledger[mode].update(
                mass=mass.round(9).tolist(), texts=[p["text"] for p in proposals]
            )
            stats["stages"]["attention"] = trace(
                softmax(log.reshape(len(x), -1), axis=1)
            )
            if valid.all():
                stats["stages"]["return"] = trace(np.stack(rows))
            # Exercise real float packets, without feeding expected events or answers.
            a = x.astype("<f4")
            u = np.vstack([unpack(encode(row[None])) for row in a])
            np.testing.assert_array_equal(a, u)
            stats["packetChanges"] = int((decode(m.logits(u, b), mode)[0] != ids).sum())
            directional = log[:, :, ::2].reshape(len(x), -1).round(9)
    return ledger, stats, directional


def free(w, m, b, stats):
    lines, rows = dense(w)
    cross = json.loads((OLD / "cross-attention.json").read_text())
    names = list(
        dict.fromkeys(t for strings in cross.values() for t in strings if t.strip())
    )
    mapping = dict(zip(names, archive(w, "intervention", names), strict=True))
    for key, v in cross.items():
        rows[key] = np.stack([mapping[t] if t.strip() else np.zeros(1024) for t in v])
    stats["stages"]["slots"] = trace(np.load(w / "slots.npy").astype(float))
    out = {}
    for key, v in rows.items():
        ok = np.linalg.norm(v, axis=1) > 0
        ids = np.full(len(v), -1)
        if ok.any():
            ids[ok] = decode(m.logits(v[ok], b), "phase")[0]
        stats["stages"][key + "Return"] = trace(v)
        out[key] = ids.tolist()
    return out


def run(w, d):
    verify(w)
    d.mkdir(exist_ok=True, parents=True)
    train = training(w)
    m = PhaseReader(train, True)
    old = Reader(train)
    np.testing.assert_allclose(m.Q, old.mem.scale**2)
    save(
        d / "fit.json",
        dict(
            Q=m.Q,
            scale=m.scale.tolist(),
            center=m.center.tolist(),
            weights={k: v.tolist() for k, v in m.weights.items()},
        ),
    )
    for tag, cases, x, b, texts, returns in panels(w):
        b = b.reshape(-1, 4, 1024)
        ledger, stats, logits = predict(m, old, x, b, cases, texts, returns)
        if tag == "short":
            save(d / "dense.json", free(w, m, b, stats))
        save(d / (tag + ".json"), ledger)
        save(d / (tag + "-trace.json"), stats)
        save(d / (tag + "-scores.json"), logits.tolist())


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
