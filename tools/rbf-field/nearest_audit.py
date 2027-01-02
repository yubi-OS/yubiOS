"""Public join of independently frozen Q47 receiver results."""

import argparse
from collections import Counter
from pathlib import Path
import numpy as np
from nearest_data import OUT, N, FORM, block, check
from q45_freeze import load
from q46_audit import report


def interval(num, den, draws):
    """Pool counts after resampling entire blocks. Undefined ratios stay missing."""
    num = np.asarray(num, dtype=np.int64)
    den = np.asarray(den, dtype=np.int64)
    if num.shape != den.shape or den.ndim != 1:
        raise ValueError("one count per block")
    a, b = int(num.sum()), int(den.sum())
    d = den[draws].sum(1)
    v = d > 0
    values = num[draws].sum(1)[v] / d[v]
    keep = b > den
    omit = (a - num[keep]) / (b - den[keep])
    return dict(
        numerator=a,
        denominator=b,
        estimate=a / b if b else None,
        ci=np.quantile(values, [0.025, 0.975]) if len(values) else None,
        undefined=int((~v).sum()),
        contributing=int((den > 0).sum()),
        omitOne=[omit.min(), omit.max()] if len(omit) else None,
    )


def score(target, pred, weight, draws):
    # Arrays are block x eligible direction, final axis of pred is reader.
    z, n, p = pred.transpose(2, 0, 1)
    ok = z == target
    native = n == target
    phase = p == target
    bad = (~native) & (~phase)
    shared = bad & (n == p)
    right = native & phase

    def totals(x):
        return (weight * x).sum(1)

    def stat(x, base=1):
        return interval(totals(x), totals(base), draws)

    def paired(y):
        return dict(
            repaired=totals(ok & ~y).sum(),
            harmed=totals(~ok & y).sum(),
            gain=stat(ok.astype(int) - y),
        )

    return dict(
        accuracy=stat(ok),
        native=stat(native),
        phase=stat(phase),
        vsNative=paired(native),
        vsPhase=paired(phase),
        bothWrong=totals(bad).sum(),
        sharedMisses=stat(shared),
        recovery=stat(shared & ok, shared),
        jointLoss=stat(right & ~ok, right),
        reversed=totals(z == (target ^ 1)).sum(),
        otherEvent=totals((z // 2) != (target // 2)).sum(),
    )


def public_join(i, a, requests):
    rows, events, state, ids, order = block(i)
    pred = np.array(a["local"])
    if pred.shape != (72, 3) or pred.min() < 0 or pred.max() >= 20 or a["minGap"] <= 0:
        raise ValueError("decision")
    global_id = np.asarray(ids)[pred]
    by_fact = np.empty((24, 3, 3), int)
    for j, s in enumerate(rows["messages"]):
        token = order[j]
        t, g = divmod(token, 3)
        actor, v, b = events[t]
        assert (
            s
            == [
                f"Report — {b} was {v} by {actor}.",
                f"Report — {actor} {v} {b}.",
                f"The record confirms that {b} was {v} by {actor}.",
            ][g]
        )
        by_fact[t, g] = global_id[j]
    target = np.array([t for t in range(24) if state[t // 2] == "single"])
    assert len(target) == 16 and set(target) <= set(ids)
    assert len(requests) == 48 and len({x[0] for x in requests}) == 48
    count = np.zeros(24, int)
    byte = []
    for row, t, r, n in requests:
        assert 0 <= row < 96 and t in ids
        truth = row % 48 // 2
        st = state[truth // 2]
        expected = (
            st if st in ("unknown", "conflict") else ("yes" if t == truth else "no")
        )
        assert r == expected
        if r == "yes":
            assert t in target and 0 < n <= 8192
            count[t] += 1
            text = rows["messages"][order.index(3 * t)]
            byte.append([n, len(text.encode())])
        else:
            assert n == 0
    return target, by_fact[target], count[target], byte


def audit(folder):
    check()
    predictions = load(folder / "predictions.json")
    queue = load(folder / "requests.json")
    assert len(predictions) == len(queue) == N
    parts = [public_join(i, p, q) for i, (p, q) in enumerate(zip(predictions, queue))]
    target, pred, paid = [np.stack([a[j] for a in parts]) for j in range(3)]
    sizes = np.array([b for a in parts for b in a[3]])
    assert sizes[:, 1].max() <= 128 and len(sizes) == paid.sum()
    draws = np.random.default_rng(5691316).integers(0, N, (50000, N))
    results = {}
    for g, name in enumerate(FORM):
        estimates = {
            key: score(target, pred[:, :, g], weight, draws)
            for key, weight in dict(
                eligible=np.ones_like(paid),
                paid=paid,
                distinct=paid > 0,
                skipped=paid == 0,
            ).items()
        }
        z = pred[:, :, g, 0]
        pair = (z == target).reshape(N, 8, 2)
        bypair = z.reshape(N, 8, 2)
        estimates["pairs"] = dict(
            exact=pair.all(2).sum(),
            collapse=(bypair[:, :, 0] == bypair[:, :, 1]).sum(),
            swap=(z == (target ^ 1)).reshape(N, 8, 2).all(2).sum(),
        )
        results[name] = estimates
    primary = results["passive"]["eligible"]
    acc = primary["accuracy"]
    rec = primary["recovery"]
    oldA = 569 / 576
    oldR = 13 / 16
    criteria = dict(
        accuracyFloor=oldA - 0.01,
        accuracyPassed=acc["ci"][0] >= oldA - 0.01,
        recoveryPassed=rec["contributing"] >= 10
        and rec["ci"] is not None
        and rec["ci"][0] > 0.5,
        oldAccuracyInside=acc["ci"][0] <= oldA <= acc["ci"][1],
        oldRecoveryInside=rec["ci"] is not None
        and rec["ci"][0] <= oldR <= rec["ci"][1],
    )
    counts = []
    cases = []
    for i in range(N):
        z, n, p = pred[i, :, 0].T
        t = target[i]
        miss = (n == p) & (n != t)
        broken = (n == t) & (p == t) & (z != t)
        counts.append(
            [(z == t).sum(), miss.sum(), (miss & (z == t)).sum(), broken.sum()]
        )
        for j in np.flatnonzero(miss | (z != t)):
            cases.append([i, t[j], block(i)[1][t[j]], z[j], n[j], p[j], paid[i, j]])
    assert np.array(counts).sum(0).tolist() == [
        acc["numerator"],
        rec["denominator"],
        rec["numerator"],
        primary["jointLoss"]["numerator"],
    ]
    return dict(
        blocks=N,
        comparisons=results,
        criteria=criteria,
        blockCounts=counts,
        minCosineGap=min(p["minGap"] for p in predictions),
        exceptions=cases,
        evidence=dict(
            checks=N * 48,
            replies=dict(Counter(r for q in queue for _, _, r, _ in q)),
            silence=N * 96 - paid.sum(),
            maxPacket=sizes[:, 0].max(),
            maxText=sizes[:, 1].max(),
            unsupported=0,
            packetBytes=sizes[:, 0].sum(),
            textBytes=sizes[:, 1].sum(),
            returnBytes=paid.sum() * 4096,
        ),
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    report(a.out, "results", audit(a.out), a.write)
