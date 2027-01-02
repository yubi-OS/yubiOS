"""Stage diagnostics. Only execute after the prediction freeze."""

import numpy as np
import torch
from scipy.special import softmax
from transport_data import ROOT, PANELS, data, r, records, prior, inputs, load
from transport_roles import Transport
from transport_free import bank


def focus(f, x, y):
    R = f.x
    mean = R.mean(0)
    U = np.linalg.svd(R - mean, full_matrices=False)[2]
    U *= np.sign(U[np.arange(len(U)), abs(U).argmax(1)])[:, None]
    a = (R - mean) @ U[:48].T
    b = (x - mean) @ U[:48].T
    c = (y - mean) @ U[:48].T
    cut = np.median(a, axis=0)
    counts = [1]
    k = 0
    for j in range(1, 49):
        counts.append(len(np.unique(a[:, :j] > cut[:j], axis=0)))
        if np.log2(counts[-1] / counts[-2]) < 0.5:
            break
        k = j
    if k == 0:
        raise ValueError("no stable prefix")
    sphere = lambda z: r.unit(np.column_stack([2 * z, 1 - (z * z).sum(1)]))
    radius = np.sqrt(np.mean((a[:, :2] ** 2).sum(1)))
    same = lambda v, t: float(np.mean((r.unit(v) * r.unit(t)).sum(1)))

    def curve_basis(z):
        phase = np.pi * (z[:, :1] - a[:, 0].min()) / np.ptp(a[:, 0])
        return np.column_stack(
            [
                np.ones(len(z)),
                np.sin(phase * np.arange(1, 9)),
                np.cos(phase * np.arange(1, 9)),
            ]
        )

    B = curve_basis(a)
    fit = np.linalg.solve(B.T @ B + 0.01 * np.eye(B.shape[1]), B.T @ R)
    # One finite edit to the leading bit in each frozen frame.
    flip = lambda z: z + 2 * (cut[0] - (z - mean) @ U[0])[:, None] * U[0]

    def delta(z):
        def margin(m):
            p = softmax(32 * (m @ R.T), axis=1) @ f.hot
            return np.log(p[np.arange(len(m)), i] / p[np.arange(len(m)), j])

        return margin(flip(z)) - margin(z)

    i, j = np.argsort(-(softmax(32 * x @ R.T, axis=1) @ f.hot), axis=1)[:, :2].T
    rng = np.random.default_rng(4407)
    bits = lambda z: z[:, :k] > cut[:k]
    agree = lambda z: int(np.all(bits(b) == bits(z), axis=1).sum())
    null = [agree(c[rng.permutation(len(c))]) for _ in range(999)]
    return dict(
        counts=counts,
        k=k,
        prefixSame=agree(c),
        permutedMean=float(np.mean(null)),
        sphereCos=same(sphere(b[:, :2] / radius), sphere(c[:, :2] / radius)),
        pc48Cos=same(b, c),
        curveCos=same(curve_basis(b) @ fit, curve_basis(c) @ fit),
        deltaSignSame=int(sum(np.sign(delta(x)) == np.sign(delta(y)))),
        pc12=float(a[:, :2].var(0).sum() / R.var(0).sum()),
    )


@torch.inference_mode()
def stages(model, panel):
    q, x, v, A, names = inputs(panel)
    keys = records() if panel == "new" else prior.records()
    truth = [list(z[1:4]) for z in keys]
    rows = data.read(ROOT / (panel + "-decisions.json"))
    reports = {}

    def stats(t):
        h = [a == b for a, b in zip(t, truth)]
        old = [row["proposals"]["full"] for row in rows]
        base = [b == g for b, g in zip(old, truth)]
        return dict(
            hits=sum(h),
            changed=sum(a != b for a, b in zip(t, old)),
            losses=sum(a and not b for a, b in zip(base, h)),
            repairs=sum(b and not a for a, b in zip(base, h)),
        )

    source = (
        lambda z: 0.4 * z["source"][0] + 0.4 * z["source"][1] + 0.2 * z["source"][2]
    )
    signed = lambda z, d: r.triple(
        r.bind(z, names), r.VERBS.index(d["proposals"]["marker"][1]), source(d)
    )
    reports["preWrite"] = stats([signed(s, z) for s, z in zip(q, rows)])
    # Average only the paired representation of one slot. Preserve the symmetric component.
    for j, name in enumerate(
        ["native", "lens", "landmark", "occupancy", "reciprocal", "walsh"]
    ):

        def erase(_, args):
            a = args[0].clone()
            a[0::2] = a[1::2] = (a[0::2] + a[1::2]) / 2
            return (a,)

        hook = model.net.views[j].register_forward_pre_hook(erase)
        try:
            pred = model.infer(q, x, v, A, names)
        finally:
            hook.remove()
        reports[name] = stats([z["proposals"]["full"] for z in pred])
        reports[name]["plain"] = sum(
            z["proposals"]["plain"] == g for z, g in zip(pred, truth)
        )
    # All late representations after re-encoding still use a vector alone.
    return reports


if __name__ == "__main__":
    model = Transport(prior="empirical")
    cache = load("echo")
    y = np.stack(
        [cache[t] for t in data.read(ROOT / "open-decisions.json")["selected"]]
    )
    result = {"focus": focus(model.frame, bank(), y)}
    for panel in PANELS:
        result[panel] = stages(model, panel)
    data.save(ROOT / "diagnostics.json", result)
    print(result)
