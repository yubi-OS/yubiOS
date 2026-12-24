"""Run the seven unnumbered post-Q45 diagnostics on pinned SSM inputs."""

import argparse
from pathlib import Path
import numpy as np
from decoder import lift
from group_attention import Memory, VIEWS
from group_bank import archive, training
from group_math import field, trace, unit
from group_trace import chart
from q45_freeze import ROOT, load, PhaseReader, read
from entropy_math import (
    codes,
    chain,
    gaussian,
    h,
    partition,
    processing,
    renyi,
    thermal,
)
from entropy_audit import audit, record, verify

GRID = (8, 16, 32, 64, 128, 256, 512, 1024)


def concentration(p):
    return dict(
        shannon=renyi(p).mean(),
        collision=renyi(p, 2).mean(),
        minimum=renyi(p, np.inf).mean(),
        effective=(2 ** renyi(p, 2)).mean(),
    )


def geometry(mem, x, y, v, *, check_q45=True):
    stages = {}
    samples = []

    def observe(name, z):
        if name == "null":
            samples.append(h(codes(z)))
        else:
            stages[name] = z

    original = load(ROOT / "trace.json") if check_q45 else None
    stats = chart(mem.ref, x, {}, observe=observe)
    if (check_q45 and stats != original["chart"]) or len(samples) != 128:
        raise ValueError("Q45 chart drift")
    ref = h(codes(stages.pop("reference")))
    parts = {f"prefix{n}": partition(y, v, stages["bits"][:, :n]) for n in range(1, 9)}
    parts.update(
        {k: partition(y, v, np.round(z, 12)) for k, z in stages.items() if k != "bits"}
    )
    views = mem.views(x)
    occ = views[2] ** 2
    np.testing.assert_allclose(occ.sum(1), 1, atol=1e-12, rtol=0)
    spectrum = {}
    for name, z in zip(VIEWS[:-1], views, strict=True):
        energy = np.array(trace(occ if name == "occupancy" else z)["energy"])
        if check_q45:
            np.testing.assert_allclose(energy, original["stages"][name]["energy"])
        spectrum[name] = dict(
            total=concentration(energy / energy.sum()),
            nonconstant=concentration(energy[1:] / energy[1:].sum()),
        )
    growth = {}
    for beta in (32, 64):
        w, g = field(views[1], mem.R, beta)
        _, c = thermal(views[1] @ mem.R.T, beta)
        expected = int((g > 0).sum())
        if check_q45 and expected != original["stability"]["positive"][int(beta == 64)]:
            raise ValueError("growth drift")
        classes = w.reshape(len(x), -1, 4).sum(2)
        if beta == 32:
            np.testing.assert_allclose(classes, occ)
        growth[str(beta)] = dict(
            positive=expected,
            heat=c.mean(),
            heatPositive=c[g > 0].mean(),
            heatOther=c[g <= 0].mean(),
            landmark=concentration(w),
            classes=concentration(classes),
        )
    return dict(
        chart=stats,
        partitions=parts,
        referenceBits=ref,
        nullMeanBits=np.mean(samples),
        nullSDBits=np.std(samples),
        spectrum=spectrum,
        growth=growth,
    )


def noise_probe(keys, queries):
    # Oracle grouping for diagnosis only. The axis comes exclusively from the keys.
    axis = unit(keys[:, :2].mean(1) - keys[:, 2:].mean(1))
    r = np.einsum("efk,ek->ef", queries, axis)
    r -= r.mean(1, keepdims=True)
    # Fixed projection units across frames, with no per-event standardization.
    r *= 10
    out = {}
    for s in (0.25, 1.0, 2.0):
        m = gaussian(r, s)
        d = 1e-4
        derivative = (gaussian(r, s + d)[:, :2] - gaussian(r, s - d)[:, :2]) / (2 * d)
        error = np.abs(derivative - m[:, 2:] / 2)
        if error.max() > 1e-6 or (m[:, 3] > m[:, 2] + 1e-10).any():
            raise ArithmeticError(("Gaussian derivative", error.max()))
        out[str(s)] = dict(
            inputBits=m[:, 0].mean() / np.log(2),
            directionBits=m[:, 1].mean() / np.log(2),
            mmse=m[:, 2].mean(),
            between=m[:, 3].mean(),
            maxError=error.max(),
        )
    return out


def sweep(x, keys, ids, y, v):
    scores = x @ keys.reshape(-1, 1024).T
    old = None
    grid = {}
    for beta in GRID:
        p, c = thermal(scores, beta)
        joint = p.reshape(len(p), -1, 2, 2)
        terms = chain(joint)
        mass = joint.sum(3).reshape(len(p), -1)
        pred = ids[mass.argmax(1)]
        correct = pred == y
        old = pred if old is None else old
        event = joint.sum((2, 3))
        pos = np.searchsorted(ids, y)
        i = np.arange(len(y))
        # Observed log loss, separate from the model's own entropy.
        actual = p[i, 2 * pos + v]
        logloss = -np.log2(np.column_stack([event[i, pos // 2], mass[i, pos], actual]))
        loss = np.diff(logloss, axis=1, prepend=0)
        grid[str(beta)] = dict(
            heat=c.mean(),
            heatHarmed=(
                c[(~correct) & (old == y)].mean()
                if ((~correct) & (old == y)).any()
                else None
            ),
            heatRepaired=(
                c[correct & (old != y)].mean() if (correct & (old != y)).any() else None
            ),
            terms=terms.mean(0),
            logLoss=loss.mean(0),
            events=concentration(event),
            correct=correct.sum(),
            eventCorrect=(ids[::2][event.argmax(1)] // 2 == y // 2).sum(),
            repaired=(correct & (old != y)).sum(),
            harmed=((~correct) & (old == y)).sum(),
        )
        old = pred
    return grid


def transport(model, x, keys, returns, visible, y, texts):
    table = load(ROOT / "receivers.json")["table"]
    offers = load(ROOT / "offers.json")
    ids = (np.array(visible)[:, None] * 2 + [0, 1]).ravel()
    scores, _ = read(model, x, keys)
    receive, _ = read(model, returns, keys)
    # Verify actual S14 -> S15 maps including all possible emitted receipts.
    # Any restriction to the verified subset (plus a distinct silence symbol)
    # inherits determinism. This also checks non-increasing information.
    receiptCodes = codes(returns)
    if len(np.unique(receiptCodes)) != len(texts):
        raise ValueError("receipt collision")
    paths = {}
    for name, a in scores.items():
        chosen = ids[a.argmax(1)]
        back = ids[receive[name].argmax(1)]
        np.testing.assert_array_equal(back, table[name])
        processing(ids, ids, texts[ids], receiptCodes[ids], back[ids])
        np.testing.assert_array_equal(
            chosen, np.array(offers["plans"][name + ".top.both"])[:, 0]
        )
        # Counterfactual unverified proposals only. Never pass expected IDs to a reader.
        info = processing(
            y, codes(x), chosen, texts[chosen], receiptCodes[chosen], back[chosen]
        )
        paths[name] = dict(
            bits=info,
            before=(chosen == y).sum(),
            after=(back[chosen] == y).sum(),
            repaired=((chosen != y) & (back[chosen] == y)).sum(),
            harmed=((chosen == y) & (back[chosen] != y)).sum(),
        )
    # Receiver diagnostics on distinct visible sentences, which are authored active.
    ret = returns[ids]
    p, _ = thermal(ret @ keys.reshape(-1, 1024).T, 100)
    terms = chain(p.reshape(len(ids), -1, 2, 2))
    byReceiver = {}
    for name, a in receive.items():
        wrong = ids[a[ids].argmax(1)] != ids
        byReceiver[name] = dict(
            correct=terms[~wrong].mean(0), wrong=terms[wrong].mean(0)
        )
    return dict(paths=paths, returnTerms=byReceiver)


def run(folder):
    verify(folder, ROOT / "INPUTS")
    w = folder / "q45"
    ledger = audit(w)
    record("ledger.json", ledger, False)
    train = training(folder / "group")
    mem = Memory(train)

    def matrix(tag):
        k = "test-" + tag
        return archive(w, k, load(w / (k + ".json")))

    x = matrix("queries")
    returns = matrix("returns")
    texts = np.array(load(w / "test-returns.json"))
    visible = load(w / "test.bank")["visible"]
    keys = matrix("keys").reshape(-1, 4, 1024)[visible]
    ids = (np.array(visible)[:, None] * 2 + [0, 1]).ravel()
    gold = load(w / "test.gold")
    y = np.array([g["target"] for g in gold])
    v = np.array([g["voice"] for g in gold])
    present = np.isin(y, ids)
    stats = geometry(mem, x, y, v)
    stats["transport"] = transport(
        PhaseReader(train, True), x, keys, returns, visible, y, texts
    )
    for tag, scale in [
        ("native", 1),
        ("lens", mem.scale),
        ("doubleLens", 2 * mem.scale),
    ]:

        def view(a):
            return (
                a
                if scale == 1
                else lift(a.reshape(-1, 1024), mem.pole, scale).reshape(a.shape)
            )

        z = view(x[present])
        b = view(keys)
        np.testing.assert_array_equal(
            2 * y[present] + v[present],
            np.tile(np.repeat(2 * ids, 2) + np.tile([0, 1], len(ids)), 2),
        )
        stats[tag] = dict(
            scale=scale,
            grid=sweep(z, b, ids, y[present], v[present]),
            gaussian=noise_probe(np.tile(b, (2, 1, 1)), z.reshape(-1, 4, 1024)),
        )
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    record("flow.json", run(args.folder), args.write)
