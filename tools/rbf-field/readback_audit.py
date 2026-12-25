"""Join only sealed plans. Keep the eligible set, receiver ceiling and receipt set separate."""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
from coverage_audit import intervals, source
from coverage_sparse import order_pool
from q48_data import digest, save
from q48_model import load
from readback_data import D, N, block
from readback_freeze import EPS
from scipy.stats import beta

ARMS = {"value": ("native", False), "nearest": ("nearest", False), "balanced": ("nearest", True)}
REPS = 256


def pools(y, i):
    # Evaluator samples rows only. Neither roles nor source availability enter the policy.
    rng = np.random.default_rng(629000 + i)
    by = np.argsort(y[:96], kind="stable").reshape(12, 8)
    choices = by[np.arange(12)[None, :, None], rng.random((REPS, 12, 8)).argsort(2)]
    one = choices[np.arange(REPS)[:, None], 2 * np.arange(6) + rng.integers(2, size=(REPS, 6))]
    for name, index in (("both", choices), ("single", one)):
        for r in (1, 2, 4, 8):
            yield (
                name + str(r),
                np.column_stack(
                    [index[:, :, :r].reshape(REPS, -1), np.tile(np.arange(96, 100), (REPS, 1))]
                ),
            )


def choose(pool, plan, method):
    key, balance = ARMS[method]
    s = np.array(plan["slots"][key])
    order = order_pool(pool, np.argsort(plan["order"]["value"]), s, balance)
    return order, s[order]


def mask(chosen, proposed, target):
    truth = target[chosen]
    yes = proposed == truth
    counts = np.zeros((len(chosen), 10), int)
    np.add.at(counts, (np.arange(len(chosen))[:, None], proposed), yes.astype(int))
    return counts


def pay(src, chosen, proposed, ids, text, events, states, y, read):
    assert len(set(chosen)) == len(chosen)
    log = []
    strings = []
    for j, k in zip(chosen, proposed, strict=True):
        j, k = int(j), int(k)
        t = int(ids[k])
        status = src.ask(j, t)
        yes = status == "yes"
        assert yes == bool(t == y[j] and states[t // 2] == "yes")
        size = 0
        received = -1
        if yes:
            proof, active, size = src.sent[j]
            a, v, b = events[t]
            passive = f"Report — {b} was {v} by {a}."
            assert t == proof and 0 < size <= 8192 and active == f"Report — {a} {v} {b}."
            assert text[200 + k] == passive
            if read[k] >= 0:
                received = int(ids[read[k]])
                if events[t] == events[received]:
                    strings.append(passive)
        log.append([j, t, status, size, received])
    return log, len(strings), len(set(strings))


def losses(eligible, counts, pred):
    bought = counts > 0
    good = pred == np.arange(10)
    assert not np.any(bought & ~eligible)
    return {
        "eligible": int(eligible.sum()),
        "readable": int((eligible & good).sum()),
        "verified": int(bought.sum()),
        "correct": int((good & bought).sum()),
        "before": int((eligible & ~bought).sum()),
        "after": int((bought & ~good).sum()),
        "unboughtReadable": int((eligible & good & ~bought).sum()),
        "reversed": int((bought & (pred == (np.arange(10) ^ 1))).sum()),
        "wrongEvent": int((bought & (pred >= 0) & (pred // 2 != np.arange(10) // 2)).sum()),
        "tie": int((bought & (pred < 0)).sum()),
        "total": int(counts[good].sum()),
        "positive": int(counts.sum()),
        "complete": int((good & bought).reshape(5, 2).all(1).sum()),
        "reach": int((good & bought).reshape(5, 2).any(1).sum()),
    }


def sparse(y, i, target, plan, preds):
    out = {}
    for tag, pool in pools(y, i):
        record = {}
        for arm in ARMS:
            chosen, proposed = choose(pool, plan, arm)
            counts = mask(chosen, proposed, target)
            record[arm] = {}
            if tag == "both8" and arm == "balanced":
                assert (chosen == plan["order"]["balancedNearest"][:50]).all()
            for label, pred in preds.items():
                if arm != "balanced" and label != "nearest":
                    continue
                ok = pred == np.arange(10)
                got = counts > 0
                record[arm][label] = [
                    float(got.sum(1).mean()),
                    float(got[:, ok].sum(1).mean()),
                    float(counts[:, ok].sum(1).mean()),
                    float(got[:, ~ok].sum(1).mean()),
                ]
        out[tag] = record
    return out


def orientation(entry, eligible):
    g = np.array(entry["cosines"])
    p = np.array(entry["returns"]["nearest"])
    own = np.arange(10)
    rev = own ^ 1
    a, b = g[own, own].T
    c, d = g[own, rev].T
    gap = np.maximum(a, b) - np.maximum(c, d)
    extra = np.maximum(0, a - b) - np.maximum(0, c - d)
    np.testing.assert_allclose(gap, b - d + extra, atol=1e-14, rtol=0)
    # Canonical signed margins for two probes, compared only here after prediction.
    pos, neg = gap.reshape(5, 2).T
    bias = (pos - neg) / 2
    signal = (pos + neg) / 2
    inside = eligible[::2]
    pair = eligible & ((p // 2) == (own // 2))
    swapped = pair & (p == rev)
    ppass = np.array(entry["returns"]["passive"])
    opposite = signal < -abs(bias) - EPS
    identical = abs(bias) > abs(signal) + EPS
    both = signal > abs(bias) + EPS
    selfHits = (p == own).reshape(5, 2)
    same = p[::2] == p[1::2]
    assert np.array_equal(both, both & (pos > EPS) & (neg > EPS))
    return {
        "sameEventReversal": int(swapped.sum()),
        "oppositeActive": int((swapped & (c > d)).sum()),
        "oppositePassive": int((swapped & (c <= d)).sum()),
        "correctPassiveMargin": int((swapped & (b > d)).sum()),
        "passiveRepairs": int((eligible & (p != own) & (ppass == own)).sum()),
        "passiveDamages": int((eligible & (p == own) & (ppass != own)).sum()),
        "collapse": int((inside & same).sum()),
        "complete": int((inside & selfHits.all(1)).sum()),
        "fullSwap": int((inside & swapped.reshape(5, 2).all(1)).sum()),
        "localBias": int((inside & identical).sum()),
        "localSwap": int((inside & opposite).sum()),
        "localBoth": int((inside & both).sum()),
        "gaps": gap[eligible].tolist(),
        "signal": signal[inside].tolist(),
        "bias": bias[inside].tolist(),
    }


def analyze(root, i, entry):
    texts, events, states, ids, y = block(i)
    assert texts == load(root / f"{i}.json")
    data = np.fromfile(root / f"{i}.f32", "<f4").reshape(280, -1)
    src = source(data[100:200], events, states, y, texts)
    eligible = np.array([states[t // 2] == "yes" for t in ids])
    reverse = {t: k for k, t in enumerate(ids) if eligible[k]}
    target = np.array([reverse.get(t, -1) for t in y])
    preds = {key: np.array(z) for key, z in entry["returns"].items()}
    plan = entry["plan"]
    # Lock the first sparse draw, then use all 256 for the source-rule simulation.
    small = next(p for name, p in pools(y, i) if name == "both1")[:1]
    full = np.arange(100)[None]
    report = {
        "orientation": orientation(entry, eligible),
        "sparse": sparse(y, i, target, plan, preds),
    }
    receipts = {}
    for tag, pool in (("full", full), ("one", small)):
        report[tag] = {}
        receipts[tag] = {}
        for arm in ARMS:
            chosen, proposed = choose(pool, plan, arm)
            counts = mask(chosen, proposed, target)[0]
            log, hits, distinct = pay(
                src, chosen[0], proposed[0], ids, texts, events, states, y, preds["nearest"]
            )
            out = losses(eligible, counts, preds["nearest"])
            assert len(log) == pool.size // 2 and (hits, distinct) == (out["total"], out["correct"])
            assert out["after"] == out["reversed"] + out["wrongEvent"] + out["tie"]
            report[tag][arm] = out
            receipts[tag][arm] = log
            if arm == "balanced":
                report[tag]["receivers"] = {
                    key: losses(eligible, counts, p) for key, p in preds.items()
                }
                # All-row proposal check isolates the 8-check budget from single-probe scarcity.
                allcounts = mask(pool, np.array(plan["slots"]["nearest"])[pool], target)[0]
                report[tag]["allRows"] = losses(eligible, allcounts, preds["nearest"])
                report[tag]["allRowsVerifiedMask"] = (allcounts > 0).astype(int).tolist()
                report[tag]["verifiedMask"] = (counts > 0).astype(int).tolist()
                report[tag]["receiversChanged"] = {}
                for key, p in preds.items():
                    actual = preds["nearest"] == np.arange(10)
                    alt = p == np.arange(10)
                    report[tag]["receiversChanged"][key] = [
                        int(((counts > 0) & ~actual & alt).sum()),
                        int(((counts > 0) & actual & ~alt).sum()),
                    ]
        assert (
            abs(
                report[tag]["balanced"]["verified"]
                - report[tag]["balanced"]["correct"]
                - report[tag]["balanced"]["after"]
            )
            == 0
        )
    for label, p in preds.items():
        report["readable_" + label] = ((p == np.arange(10)) & eligible).astype(int).tolist()
    src.ask.cache_clear()
    return report, receipts


def ratio(numerator, denominator, draws):
    a = np.array(numerator)
    b = np.array(denominator)
    d = b[draws].sum(1)
    if b.sum() == 0 or np.any(d == 0):
        return None
    return [float(a.sum() / b.sum()), *np.quantile(a[draws].sum(1) / d, [0.0125, 0.9875]).tolist()]


def fixed(rows, tag, draws):
    def vec(arm, key):
        return np.array([b[tag][arm][key] for b in rows])

    d = vec("balanced", "correct")
    base = vec("value", "correct")
    v = vec("balanced", "verified")
    r = vec("balanced", "readable")
    changes = d - base
    failed = int((d < r).sum())
    out = {}
    for arm in [*ARMS, "allRows"]:
        out[arm] = {key: sum(b[tag][arm][key] for b in rows) for key in rows[0][tag][arm]}
        out[arm]["vsValue"] = intervals(vec(arm, "correct") - base, draws)
        out[arm]["vsValueTotal"] = intervals(vec(arm, "total") - vec("value", "total"), draws)
    out.update(
        ceilingFraction=ratio(d, r, draws),
        endToEnd=ratio(d, vec("balanced", "eligible"), draws),
        receiverAccuracy=ratio(d, v, draws),
        missBlocks=failed,
        missUpper95=float(beta.ppf(0.95, 1 + failed, N - failed)) if failed < N else 1.0,
        paired=[int((changes > 0).sum()), int((changes == 0).sum()), int((changes < 0).sum())],
    )
    out["receivers"] = {}
    for label in rows[0][tag]["receivers"]:
        alt = [b[tag]["receivers"][label] for b in rows]
        summary = {k: sum(a[k] for a in alt) for k in alt[0]}
        diff = np.array([a["correct"] for a in alt]) - d
        summary["vsNearest"] = intervals(diff, draws)
        summary["readableDelta"] = intervals(np.array([a["readable"] for a in alt]) - r, draws)
        summary["repairsLosses"] = np.sum(
            [b[tag]["receiversChanged"][label] for b in rows], 0
        ).tolist()
        out["receivers"][label] = summary
    return out


def reduced(rows, draws):
    out = {}
    for tag in rows[0]["sparse"]:
        eligible = 6 if tag.startswith("both") else 3

        def vals(key, label="nearest", tag=tag):
            return np.array([b["sparse"][tag][key][label] for b in rows])

        q = vals("balanced")
        record = {
            "verified": float(q[:, 0].mean()),
            "correct": float(q[:, 1].mean()),
            "allCorrect": float(q[:, 2].mean()),
            "before": float(eligible - q[:, 0].mean()),
            "after": float(q[:, 3].mean()),
            "accuracyGivenYes": ratio(q[:, 1], q[:, 0], draws),
            "arms": {},
            "receivers": {},
        }
        for arm in ARMS:
            z = vals(arm)
            record["arms"][arm] = {
                "correct": float(z[:, 1].mean()),
                "balancedMinus": intervals(q[:, 1] - z[:, 1], draws),
            }
        for label in rows[0]["sparse"][tag]["balanced"]:
            z = vals("balanced", label)
            record["receivers"][label] = {
                "correct": float(z[:, 1].mean()),
                "vsNearest": intervals(z[:, 1] - q[:, 1], draws),
            }
        out[tag] = record
    return out


def audit(root):
    lock = load(D / "blind.json")
    manifest = load(D / "manifest.json")
    assert (
        digest(D / "manifest.json") == lock["manifest"]
        and digest(D / "protocol.json") == lock["protocol"]
    )
    assert digest(root / "plans.json") == lock["plans"]
    for i in range(N):
        assert digest(root / f"{i}.json") == manifest["text"][str(i)]
        assert digest(root / f"{i}.f32") == lock["vectors"][str(i)]
    plans = load(root / "plans.json")
    assert len(plans) == N
    rows, logs = zip(*(analyze(root, i, z) for i, z in enumerate(plans)), strict=True)
    save(root / "receipts.json", logs)
    save(root / "blocks.json", rows)
    ix = np.random.default_rng(62011).integers(N, size=(50000, N))
    out = {tag: fixed(rows, tag, ix) for tag in ("full", "one")}
    for tag in ("full", "one"):
        out[tag]["verdicts"] = dict(Counter(item[2] for b in logs for item in b[tag]["balanced"]))
    out["sparse"] = reduced(rows, ix)
    o = [b["orientation"] for b in rows]
    out["orientation"] = {
        k: sum(b[k] for b in o) for k in o[0] if k not in ("bias", "signal", "gaps")
    }
    out["orientation"]["meanBiasMagnitude"] = float(np.abs([b["bias"] for b in o]).mean())
    out["orientation"]["meanSignal"] = float(np.mean([b["signal"] for b in o]))
    out["orientation"]["gapQuantiles"] = np.quantile(
        [b["gaps"] for b in o], [0.05, 0.25, 0.5, 0.75, 0.95]
    ).tolist()
    v = np.array([b["full"]["verifiedMask"] for b in rows], bool)
    u = np.array([b["one"]["verifiedMask"] for b in rows], bool)
    ok = np.array([b["readable_nearest"] for b in rows], bool)
    out["shared"] = {
        name: [int(mask.sum()), int((mask & ~ok).sum())]
        for name, mask in (("both", u & v), ("denseOnly", v & ~u), ("sparseOnly", u & ~v))
    }
    out["receipts"] = digest(root / "receipts.json")
    out["blocks"] = digest(root / "blocks.json")
    out["unsupported"] = 0
    out["unsafeUpper95"] = 1 - 0.05 ** (1 / N)
    out["replicated"] = (
        out["full"]["ceilingFraction"][0] >= 0.95
        and out["full"]["balanced"]["vsValue"][1] > 0
        and out["unsupported"] == 0
    )
    assert abs(out["sparse"]["both8"]["correct"] * N - out["full"]["balanced"]["correct"]) < 1e-9
    return out


if __name__ == "__main__":
    root = Path(sys.argv[1])
    save(root / "results.json", audit(root))
