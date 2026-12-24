"""Post-freeze S0–S15 diagnostics. No feature or policy fit here."""

import argparse
import numpy as np
from scipy.linalg import hadamard
from decoder import lift
from entropy_flow import geometry, sweep, noise_probe, concentration
from entropy_math import (
    h,
    processing,
    partition,
    thermal,
    rate_distortion,
)
from group_attention import Memory
from group_bank import training
from group_trace import chart
from q45_policy import read
from q46_audit import report
from q46_information import mean_of
from q46_model import bank, matrix, historical, load
from q47_model import D, REF, HEADS, forms, margins
from q47_data import N, TOTAL, block
from q47_freeze import roots, verify


def chart_checks(mem, x):
    z = {}

    def observe(k, v):
        if k != "null":
            z[k] = v

    stats = chart(mem.ref, x, {}, observe=observe)
    assert ("curve" in z) == stats["curve"]
    pairs = np.flatnonzero(np.arange(len(x)) % 4 < 2)
    other = pairs + 2

    def diff(a):
        return a[pairs] - a[other]

    collision = [(diff(z["bits"][:, :j]) == 0).all(1).sum() for j in range(1, 9)]
    before, after = diff(z["chart"]), diff(z["atom"])
    separated = lambda d: np.linalg.norm(d, axis=1) > 1e-10
    keep, new = separated(before), separated(after)
    dot = lambda a, b: (a * b).sum(1)
    gain = z["atom"][:, 2] - z["chart"][:, 2]
    assert gain.min() > -1e-9
    a = dict(
        comparisons=len(pairs),
        samePrefix=collision,
        wasSeparated=keep.sum(),
        nowSeparated=new.sum(),
        lost=(keep & ~new).sum(),
        repaired=(~keep & new).sum(),
        signFlip=(dot(before, after) < -1e-10).sum(),
        improved=(gain > 1e-10).sum(),
        lostDespiteGain=(
            keep & ~new & ((gain[pairs] > 1e-10) | (gain[other] > 1e-10))
        ).sum(),
    )
    if "curve" in z:
        d = diff(z["curve"])
        a["curve"] = dict(
            separated=separated(d).sum(), signFlip=(dot(before, d) < -1e-10).sum()
        )
    return a


def factorial(x, k):
    # event x direction x opening x voice (passive first)
    z = x.reshape(-1, 8, 1024)
    c = hadamard(8) @ z / 8
    energy = (c * c).sum(2)
    np.testing.assert_allclose(energy.sum(1), 1, atol=1e-12)
    axis = k[:, :2].mean(1) - k[:, 2:].mean(1)
    axis /= np.linalg.norm(axis, axis=1, keepdims=True)
    signed = (c * axis[:, None, :]).sum(2)

    def change(bit):
        return np.linalg.norm(z - z[:, np.arange(8) ^ bit], axis=2).mean(1)

    role = change(4)

    def ratio(x):
        return dict(
            undefined=(x == 0).sum(),
            mean=(role[x > 0] / x[x > 0]).mean() if (x > 0).any() else None,
        )

    return dict(
        energy=energy.mean(0),
        signed=signed.mean(0),
        roleVoiceProduct=(signed[:, 4] * signed[:, 5]).mean(),
        roleOpeningProduct=(signed[:, 4] * signed[:, 6]).mean(),
        nonconstant=concentration(energy[:, 1:] / energy[:, 1:].sum(1, keepdims=True)),
        role=role.mean(),
        voice=change(1).mean(),
        opening=change(2).mean(),
        roleVoice=ratio(change(1)),
        roleOpening=ratio(change(2)),
    )


def downstream(i, plan, back, mem):
    w, folder = roots(i)
    k, ids = bank(w)
    ret = forms(folder, ids)
    model = historical(REF)
    s = read(model, ret.reshape(-1, 1024), k)[0]
    _, b, _, states = block(i)
    mask = np.array(states)[ids[::2] // 2] == "single"
    count = mask.sum()
    target = ids.reshape(-1, 2)[mask].ravel()
    # Match the permuted-bank receiver ledger before computing realized margins.
    measures = {}
    guard = []
    for j, r in enumerate(HEADS):
        actual = ids[s[r].argmax(1)].reshape(-1, 4)
        logged = np.stack(
            [
                np.array(back[op][r])[2 * ids + voice]
                for op in ("returns", "alternate")
                for voice in (1, 0)
            ],
            1,
        )
        np.testing.assert_array_equal(actual, logged)
        A, B, rho, edge = margins(s[r])[mask].transpose(2, 0, 1)
        guard.append(rho)
        prob = np.array(plan["probs"])[mask, :, 7 + j]
        assert np.array_equal(
            (rho > 0) & (edge > 0),
            (actual == ids[:, None]).reshape(-1, 2, 4)[mask].all(1),
        )
        measures[r] = dict(
            A=A.mean(0),
            absB=abs(B).mean(0),
            rho=rho.mean(0),
            signBrier=((prob - (rho > 0)) ** 2).mean(0),
            positive=(rho > 0).mean(0),
            marginOther=edge.mean(0),
            lostEvent=(edge < 0).sum(0),
            swap=(A < -abs(B)).sum(0),
            collapse=(abs(B) > abs(A)).sum(0),
            tie=(abs(A) == abs(B)).sum(0),
        )
    weaker = np.minimum(*guard)
    measures["minimumRho"] = weaker.mean(0)
    measures["selectedMinimumRho"] = weaker[
        np.arange(count), np.array(plan["rules"]["selected"])[mask]
    ].mean()
    e = ret[mask].reshape(-1, 4, 1024)
    f = factorial(ret[mask], k[mask])
    y = np.repeat(target, 4)
    v = np.tile([1, 0, 1, 0], len(target))
    op = np.tile([0, 0, 1, 1], len(target))
    choices = np.repeat(np.array(plan["rules"]["selected"])[mask], 2)
    info = {}
    for r in HEADS:
        result = ids[s[r].argmax(1)].reshape(-1, 2, 4)[mask].ravel()
        part = partition(y, v, result)
        part["opening"] = h(result, y, v, op) - h(result, y, v)
        info[r] = part
    for name, rule in (("passive", np.zeros_like(choices)), ("selected", choices)):
        idx = np.arange(len(target))
        q = e[idx, rule]
        texts = load(w / "returns.json"), load(w / "alternate.json")
        u = [texts[g // 2][2 * t + 1 - g % 2] for t, g in zip(target, rule)]
        out = {}
        for r in HEADS:
            decision = (
                ids[s[r].argmax(1)].reshape(-1, 2, 4)[mask].reshape(-1, 4)[idx, rule]
            )
            out[r] = dict(
                bits=processing(target, target, u, q, decision),
                distortion=np.mean(
                    (decision != target).astype(float) + (decision // 2 != target // 2)
                ),
            )
        info[name] = out
    # Contrast pre-source bottlenecks with the new post-source channel above.
    y = np.arange(96) % 48 // 2
    v = np.arange(96) % 2
    first = np.array(plan["first"])
    info["pre"] = {
        name: partition(y, v, z)
        for name, z in (("event", first // 2), ("directed", first))
    }
    info["pre"]["processing"] = processing(y, matrix(w, "queries"), first, first // 2)
    # Thermal peaks on neutral proxies, observed pair changes at the locked decision.
    p = np.array(plan["rules"]["selected"])[mask]
    z = (
        k[mask].reshape(-1, 2, 2, 1024)[:, :, 1].reshape(-1, 1024)
        @ k.reshape(-1, 1024).T
    )
    peak = np.stack(
        [
            thermal(z, beta)[1].reshape(-1, 2).mean(1)
            for beta in [8, 16, 32, 64, 128, 256, 512, 1024]
        ]
    ).max(0)
    correct = (
        np.stack(
            [
                s[r].argmax(1).reshape(-1, 4) == np.arange(len(ids))[:, None]
                for r in HEADS
            ]
        )
        .all(0)
        .reshape(-1, 2, 4)[mask]
        .all(1)
    )
    delta = correct[np.arange(count), p].astype(int) - correct[:, 0]
    return dict(mechanism=measures, factorial=f, information=info), peak, delta


def analyze(indices, plans, backs):
    mem = Memory(training(REF))
    xs = []
    ys = []
    vs = []
    grid = []
    pack = []
    peaks = []
    deltas = []
    for i in indices:
        w, _ = roots(i)
        x = matrix(w, "queries")
        k, ids = bank(w)
        k = k[np.argsort(ids[::2])]
        ids = np.sort(ids)
        y = np.arange(96) % 48 // 2
        v = np.arange(96) % 2
        keep = np.isin(y, ids)
        xs.append(x)
        ys.append(y + i * 24)
        vs.append(v)
        frames = {}
        for name, scale in [
            ("native", 1),
            ("lens", mem.scale),
            ("doubleLens", 2 * mem.scale),
        ]:

            def view(z):
                return (
                    z
                    if scale == 1
                    else lift(z.reshape(-1, 1024), mem.pole, scale).reshape(z.shape)
                )

            z = view(x[keep])
            b = view(k)
            frames[name] = dict(
                grid=sweep(z, b, ids, y[keep], v[keep]),
                gaussian=noise_probe(np.tile(b, (2, 1, 1)), z.reshape(-1, 4, 1024)),
            )
        grid.append(frames)
        row, peak, delta = downstream(i, plans[i], backs[i], mem)
        pack.append(row)
        peaks.extend(peak)
        deltas.extend(delta)
    peak = np.asarray(peaks)
    d = np.asarray(deltas)
    heat = {
        str(j): dict(
            n=(d == j).sum(), mean=peak[d == j].mean() if (d == j).any() else None
        )
        for j in [-1, 0, 1]
    }
    x = np.vstack(xs)
    g = geometry(mem, x, np.concatenate(ys), np.concatenate(vs), check_q45=False)
    return dict(
        blocks=len(xs),
        referenceScale=mem.scale,
        geometry=g,
        collisions=chart_checks(mem, x),
        frames=mean_of(grid),
        post=mean_of(pack),
        heatPeak=heat,
    )


def run():
    for k in ("inputs", "returns"):
        verify(load(D / (k + ".json")))
    plans = load(D / "predict.json")
    backs = load(D / "back.json")
    j = np.arange(16)
    loss = (j[:, None] != j).astype(float) + (j[:, None] // 2 != j // 2)
    return dict(
        primary=analyze(range(N), plans, backs),
        transfer=analyze(range(N, TOTAL), plans, backs),
        rateDistortion={
            str(b): rate_distortion(np.ones(16) / 16, loss, b)
            for b in [0, 1, 2, 4, 6, 8, 12, 20]
        },
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    report(D, "information", run(), ap.parse_args().write)
