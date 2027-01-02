"""Retrospective transport, chart and missing-event diagnostics. No model selection."""

import sys, json
from pathlib import Path
import numpy as np
from scipy.linalg import expm
from scipy.special import softmax
from group_math import trace, field, operator_diagnostics, unit, split
from group_attention import Reader, VIEWS, decode, read, CHANNELS
from group_bank import data, TEST, sources
from group_freeze import dense


def chart(ref, x, stages, *, observe=None):
    r = ref - ref.mean(0)
    _, s, v = np.linalg.svd(r, full_matrices=False)
    cut = np.median(r @ v[:8].T, axis=0)

    def bits(y):
        return (((y - ref.mean(0)) @ v[:8].T) > cut).astype(float)

    b = bits(ref)
    q = bits(x)

    def ladder(b):
        return [len(np.unique(b[:, :n], axis=0)) for n in range(9)]

    ladder0 = ladder(b)
    n = int(np.cumprod(np.diff(np.log2(ladder0)) >= 0.5).sum())
    rng = np.random.default_rng(342)
    null = []
    f = b.copy()
    for _ in range(128):
        for i, j in rng.integers(len(b), size=(192, 2)):
            idx = np.flatnonzero(f[i] != f[j])
            f[i, idx] = rng.permutation(f[i, idx])
            f[j, idx] = 1 - f[i, idx]
        assert all(f.sum(0) == b.sum(0)) and all(f.sum(1) == b.sum(1))
        null.append(ladder(f)[n])
        if observe is not None:
            observe("null", f[:, :n].copy())

    def score(y):
        return (y - b.mean(0)) / b.std(0)

    _, ss, vv = np.linalg.svd(score(b), full_matrices=False)

    def plane(y):
        return score(y) @ vv[:2].T

    a = plane(b)
    scale = np.sqrt((a * a).sum() / len(a))

    def sphere(y):
        z = plane(y) / scale
        d = (z * z).sum(1, keepdims=True)
        return np.hstack([2 * z, 1 - d]) / (1 + d)

    def chord(y):
        return np.linalg.norm(sphere(y) - [0, 0, 1], axis=1)

    options = np.stack([q, *[np.abs(q - e) for e in np.eye(8)]], 1)
    distances = chord(options.reshape(-1, 8)).reshape(-1, 9)
    best = options[np.arange(len(q)), distances.argmin(1)]
    gain = chord(q) - chord(best)
    assert gain.min() >= -1e-10
    if observe is not None:
        observe("reference", b[:, :n])
        observe("bits", q)
        observe("chart", sphere(q))
        observe("atom", sphere(best))
    stages.update(bits=trace(q), chart=trace(sphere(q)), atom=trace(sphere(best)))
    ratio = float(ss[:2] @ ss[:2] / (ss @ ss))
    if ratio >= 0.4:

        def phi(y):
            t = plane(y)[:, 0] / a[:, 0].std()
            z = t[:, None] * np.arange(1, 5)
            return np.column_stack([np.ones(len(t)), np.cos(z), np.sin(z)])

        p = phi(b)
        C = np.linalg.solve(p.T @ p + 0.01 * np.eye(p.shape[1]), p.T @ sphere(b))
        curve = phi(q) @ C
        stages["curve"] = trace(curve)
        if observe is not None:
            observe("curve", curve)
    return dict(
        prefix=ladder0,
        held=ladder(q),
        focus=n,
        nullMean=float(np.mean(null)),
        nullSD=float(np.std(null)),
        nativePC2=float(s[:2] @ s[:2] / (s @ s)),
        bitPC2=ratio,
        curve=ratio >= 0.4,
        improved=int((gain > 1e-10).sum()),
        meanGain=float(gain.mean()),
    )


def stability(m, y):
    # Diagnostic on a fixed two-axis projection, with the query held still.
    a = m.rep.basis[:, [0, 32]]
    z = m.R @ a
    drifts = []
    positives = []
    for beta in (32, 64):
        w, g = field(y, m.R, beta)
        positives.append(int((g > 0).sum()))
        c = z[None] - (w @ z)[:, None]
        drifts.append(beta * np.einsum("nr,nri,nrj->nij", w, c, c) - np.eye(2))

    def product(omega, reverse=False):
        out = np.broadcast_to(np.eye(2), (len(y), 2, 2))
        for drift in drifts[::-1] if reverse else drifts:
            M = drift + omega * np.array([[0, -1], [1, 0]])
            out = np.stack([expm(t * np.log(2)) for t in M]) @ out
        return out

    def gain(p):
        return float(np.linalg.svd(p, compute_uv=False)[:, 0].mean())

    p = product(1)
    return dict(
        positive=positives,
        meanLargestGain=gain(p),
        symmetric=gain(product(0)),
        reverseDistance=float(np.linalg.norm(p - product(1, True), axis=(1, 2)).mean()),
    )


def run(w, d):
    T, X, B, Y = data(w)
    x = X.reshape(-1, 1024)
    reader = Reader(T)
    m = reader.mem
    ops = operator_diagnostics(m.rep, X.reshape(-1, 4, 1024))
    views = m.views(x)
    st = {k: trace(a) for k, a in zip(VIEWS[:-1], views, strict=True)}
    st["occupancy"] = trace(views[2] ** 2)
    st["rotary"] = trace(m.rotary(x, B.reshape(-1, 1024)))
    st["slots"] = trace(np.load(w / "slots.npy").astype(float))
    for k, p in zip(CHANNELS, m.rep.parts(x).transpose(1, 0, 2), strict=True):
        st["projected_" + k] = trace(p)
    chart_info = chart(m.ref, x, st)
    y = views[1]
    stab = stability(m, y)
    _, rows = dense(w)
    for k, p in rows.items():
        st[k + "Return"] = trace(p)
    receipts = dict(zip(sources()["receipt"], Y.reshape(-1, 1024), strict=True))
    gold = np.tile(np.arange(24).repeat(2), 2)
    details = {}
    for mode in ["relative", "mean", "nearest"]:
        log = reader.logits(x, B, mode)
        st[mode + "Attention"] = trace(softmax(log.reshape(len(x), -1), axis=1))
        ids, v, mass = decode(log, mode)
        assert (ids >= 0).all()
        proposals = read(reader, x, B, TEST, mode)
        out = np.stack([receipts[p["text"]] for p in proposals])
        st[mode + "Return"] = trace(out)
        after = decode(reader.logits(out, B, mode), mode)[0]
        # Mask out the complete correct orbit before the normalization. Remaining
        # scores are independent of the number and ordering of bank entries.
        mask = np.arange(len(B))[None, :] != (gold // 2)[:, None]
        missing = log[mask].reshape(len(x), -1, 4)
        wrong, _, confidence = decode(missing, mode)
        details[mode] = dict(
            before=int((ids == gold).sum()),
            after=int((after == gold).sum()),
            changed=int((after != ids).sum()),
            lost=int(((ids == gold) & (after != gold)).sum()),
            recovered=int(((ids != gold) & (after == gold)).sum()),
            missingOffers=int((wrong >= 0).sum()),
            missingMass90=int((confidence >= 0.9).sum()),
            missingMedianMass=float(np.median(confidence)),
            returned=after.tolist(),
        )
    result = dict(
        operators=ops, stages=st, chart=chart_info, stability=stab, exploratory=details
    )
    (d / "trace.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
