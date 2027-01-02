"""Post-freeze S1-S11 measurements. Contrasts and anchors always share a frame."""

import numpy as np
from group_bank import training
from q48_math import check_lens, ladder, move, nulls, share, warp
from q49_model import EPS, center, grammar, transform
from scipy.linalg import hadamard
from scipy.special import softmax


def axis(d, q):
    a, b = np.linalg.norm(d, axis=-1), np.linalg.norm(q, axis=-1)
    mask = (a > EPS) & (b > EPS)
    u = ((d * q).sum(-1)[mask] / (a[mask] * b[mask])).clip(-1, 1)
    return {
        "total": mask.size,
        "valid": u.size,
        "negative": (u < -EPS).sum(),
        "ties": (abs(u) <= EPS).sum(),
        "meanCos": u.mean() if u.size else None,
        "meanAxis": (u * u).mean() if u.size else None,
        "meanLength": a.mean(),
        "lengthRatio": (a[mask] / b[mask]).mean() if u.size else None,
    }


def measure(z, anchors):
    # [event, role, opening, voice, first/last, coordinate]
    d = z[:, 0] - z[:, 1]
    f, l = d[:, ::2], d[:, 1::2]
    power = lambda x: np.sum(x * x)
    odd = power(f - l) / (power(f - l) + power(f + l)) if power(d) > EPS else None
    return {
        "separated": (np.linalg.norm(d, axis=-1) > EPS).sum(),
        "order": axis(f, l),
        "anchor": axis(d, np.broadcast_to(anchors[:, None], d.shape)),
        "oddShare": odd,
    }


def walsh(z, t):
    cube = z.reshape(-1, 16, z.shape[-1])
    w = hadamard(16) @ cube / 16
    energy = (w * w).sum(-1)
    error = abs(energy.sum(1) - (cube * cube).sum(2).mean(1)).max()
    assert error < 1e-10
    q = t / np.linalg.norm(t, axis=1, keepdims=True).clip(EPS)
    signed = (w * q[:, None]).sum(2)
    return {
        "power": energy.mean(0),
        "signed": signed.mean(0),
        "parseval": error,
        "blocks": [
            {"power": a.mean(0), "signed": b.mean(0)}
            for a, b in zip(np.split(energy, 40), np.split(signed, 40))
        ],
    }


def chart(ref, x, k):
    mean = ref.mean(0)
    _, sv, v = np.linalg.svd(ref - mean, full_matrices=False)
    cut = np.median((ref - mean) @ v[:8].T, 0)

    def bits(a):
        return ((a - mean) @ v[:8].T > cut).astype(float)

    b = bits(ref)

    def norm(a):
        return (a - b.mean(0)) / b.std(0)

    _, s, w = np.linalg.svd(norm(b), full_matrices=False)

    def plane(a):
        return norm(a) @ w[:2].T

    def lift(a):
        t = plane(a) * np.sqrt(len(b)) / np.linalg.norm(s[:2])
        r = (t * t).sum(-1, keepdims=True)
        return np.concatenate([2 * t, 1 - r], -1) / (1 + r)

    allbits = bits(x.reshape(-1, 1024))
    key = bits(k.reshape(-1, 1024))

    def stage(f, bitsx=allbits, bitsk=key):
        z = f(bitsx).reshape(-1, 2, 8, f(bitsx[:1]).shape[-1])
        rows = f(bitsk).reshape(len(z), 2, 2, -1).mean(2)
        return measure(z, rows[:, 0] - rows[:, 1]), z[:, 0] - z[:, 1]

    result = {
        "native": share(sv**2),
        "bit": share(s**2),
        "null": nulls(b),
        "ladder": ladder(allbits),
    }
    first = []
    split = np.zeros((len(x), 8), int)
    for j in range(1, 9):
        q = allbits[:, :j].reshape(-1, 2, 8, j)
        merged = (q[:, 0] == q[:, 1]).all(2)
        first.append(merged.sum())
        split[(split == 0) & ~merged] = j
    result["firstSeparated"] = split
    result["mergedByDepth"] = first
    result["plane"], _ = stage(plane)
    assert result["plane"]["separated"] <= np.count_nonzero(split)
    result["sphere"], before = stage(lift)
    if result["bit"] >= 0.4:

        def phi(a):
            h = plane(a)[:, :1] / plane(b)[:, 0].std() * np.arange(1, 5)
            return np.column_stack([np.ones(len(h)), np.cos(h), np.sin(h)])

        design = phi(b)
        W = np.linalg.solve(design.T @ design + 0.01 * np.eye(9), design.T @ lift(b))
        result["curve"], curve = stage(lambda a: phi(a) @ W)
        result["curve"]["step"] = axis(curve, before)
    for name, pole, positive in [
        ("coverage", lift(np.ones(8)), True),
        ("origin", np.array([0.0, 0.0, 1.0]), False),
    ]:
        edited, gain = move(allbits, lift, pole, positive)
        edited_key, _ = move(key, lift, pole, positive)
        row, after = stage(lift, edited, edited_key)
        delta = (np.linalg.norm(after, axis=2) > EPS).astype(int) - (
            np.linalg.norm(before, axis=2) > EPS
        )
        row.update(
            lost=(delta < 0).sum(),
            restored=(delta > 0).sum(),
            improved=(gain > EPS).sum(),
            step=axis(after, before),
        )
        result[name] = row
    return result


def finite(x, p, s):
    h = x @ p[:, None]
    if s <= 0 or np.any(1 + h <= EPS):
        raise ValueError("positive scale and finite chart required")
    return (x - h * p) * s / (1 + h)


def audit(root, ref, A, panels):
    results = {}
    for name, blocks in panels.items():
        x = np.concatenate([z[0] for z in blocks])
        k = np.concatenate([z[1] for z in blocks])
        t = 2 * center(k)[1]
        flat = x.reshape(-1, 1024)
        d = flat - np.repeat(center(k)[0], 16, axis=0)
        mapped = transform(d, grammar(flat, A["W"]), A["full_L"], A["full_R"]).reshape(x.shape)
        report = {
            "native": measure(x, t),
            "mapped": measure(mapped, t),
            "rawWalsh": walsh(x, t),
            "mappedWalsh": walsh(mapped, t),
        }
        if name == "main":
            report["chart"] = chart(training(root / "group")[0].reshape(-1, 1024), x, k)
        p = ref.pole
        error = max(
            check_lens(a.reshape(-1, 1024), b.reshape(-1, 1024), p, ref.Q) for a, b in blocks
        )
        report["lensError"] = error
        scales = []
        finite_x = finite(flat, p, 1.0).reshape(x.shape)
        finite_k = finite(k.reshape(-1, 1024), p, 1.0).reshape(k.shape)
        report["finite"] = measure(finite_x, 2 * center(finite_k)[1])
        for s in [1.0, np.sqrt(ref.Q), ref.Q]:
            z = warp(flat, p, s).reshape(x.shape)
            a = warp(k.reshape(-1, 1024), p, s).reshape(k.shape)
            info = measure(z, 2 * center(a)[1])
            scaled = finite(flat, p, s).reshape(x.shape)
            step = axis(scaled[:, 0] - scaled[:, 1], finite_x[:, 0] - finite_x[:, 1])
            np.testing.assert_allclose(scaled, s * finite_x, rtol=0, atol=1e-12)
            assert step["negative"] == 0
            info.update(finiteStep=step, chordStep=axis(z[:, 0] - z[:, 1], x[:, 0] - x[:, 1]))
            # Sum equal-prior mass over all candidate directions/voices within an event.
            sim = np.einsum("bij,bkj->bik", z.reshape(-1, 80, 1024), a.reshape(-1, 20, 1024))
            mass = softmax(32 * sim, axis=-1).reshape(-1, 80, 5, 4).sum(-1)
            err = np.abs(mass.sum(2) - 1).max()
            assert err < 1e-12
            info.update(
                scale=s, massError=err, eventHits=(mass.argmax(2) == np.arange(80) // 16).sum()
            )
            scales.append(info)
        report["frames"] = scales
        result = []
        for j, (a, b) in enumerate(blocks):
            result.append(
                [measure(a, 2 * center(b)[1]), measure(mapped[5 * j : 5 * j + 5], 2 * center(b)[1])]
            )
        report["blocks"] = result
        results[name] = report
    return results
