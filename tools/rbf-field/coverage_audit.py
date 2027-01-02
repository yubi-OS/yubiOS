"""Open the sealed Q50 replication. Evaluate paid policies separately from counterfactual expectations."""

import sys
from collections import Counter
from itertools import combinations
from math import comb
from pathlib import Path

import numpy as np
from coverage_data import D, N, block
from q45_freeze import Source
from q48_data import digest, save
from q48_model import load
from scipy.stats import binomtest

# Fixed schedule and proposed role are independently selectable.
ARMS = {
    "baseline": ("value", "native"),
    "newOrder": ("transport", "native"),
    "newClaim": ("value", "gated"),
    "q50": ("transport", "gated"),
    "removeConfidence": ("noConfidence", "gated"),
    "nativeRoundRobin": ("balancedNative", "native"),
    "gatedRoundRobin": ("balancedQ50", "gated"),
    "factorialRoundRobin": ("balancedNearest", "nearest"),
    "factorial": ("value", "nearest"),
    "factorialValue": ("nearestValue", "nearest"),
    "neutral": ("value", "neutral"),
    "product": ("value", "product"),
    "uniformNative": ("uniform", "native"),
    "uniformGated": ("uniform", "gated"),
    "gap": ("gap", "native"),
}


def claim(t, negative=False):
    a, v, b = t
    return {"actor": a, "verb": v, "patient": b, "event": "Report", "negative": negative}


def source(raw, events, states, truth, texts):
    records = []
    for t in truth[:96]:
        s = states[t // 2]
        records.append(
            []
            if s == "unknown"
            else [claim(events[t]), claim(events[t ^ 1])]
            if s == "conflict"
            else [claim(events[t])]
        )
    negated = next(e for e in events if texts[196] == f"It is false that {' '.join(e)}.")
    records.extend([[claim(negated, True)], [], [], []])
    return Source(raw, records, events)


def coverage(counts, ok):
    mask = (counts > 0) & ok
    return {
        "distinct": int(mask.sum()),
        "total": int(counts[ok].sum()),
        "both": int(mask.reshape(-1, 2).all(1).sum()),
        "one": int(mask.reshape(-1, 2).sum(1).tolist().count(1)),
    }


def chance(n, m, k):
    # Conditional on selected rows and their proposed unordered event.
    # n of m are truly direction t, k proposals use t.
    if not n:
        return 0.0, 0.0, 0.0, 0.0
    assert 0 < n <= m and 0 <= k <= m
    return 1 - 2.0 ** (-n), n / 2, 1 - comb(m - k, n) / comb(m, n), k * n / m


def thinning(counts):
    # Post-purchase accounting only. Draw r of the eight original query forms
    # for each ordered event, without re-ranking or spending freed checks.
    return {
        f"retain{r}": sum(1 - comb(8 - int(h), r) / comb(8, r) for h in counts)
        for r in (1, 2, 4, 6, 8)
    }


def diagnostic(y, slot, sel, available, readable):
    # y includes a sentinel for absent events and nonassertions.
    pred = slot[sel]
    label = y[sel]
    counts = np.bincount(pred[pred == label], minlength=10)
    hits = coverage(counts, readable & available)
    offered = np.bincount(pred, minlength=10)
    exposures = np.zeros(10, int)
    null = np.zeros(4)
    for t in range(10):
        correctEvent = pred // 2 == t // 2
        n = int(((label == t) & correctEvent).sum())
        exposures[t] = n
        if readable[t] and available[t]:
            null += chance(n, int(correctEvent.sum()), int(offered[t]))
    # All assignments of three eligible events among the five visible.
    g = []
    for subset in combinations(range(5), 3):
        ok = np.repeat(np.isin(np.arange(5), subset), 2) & readable
        g.append([int(((counts > 0) & ok).sum()), int(counts[ok].sum())])
    mean = np.mean(g, 0)
    np.testing.assert_allclose(
        mean, 0.6 * np.array([((counts > 0) & readable).sum(), counts[readable].sum()]), atol=1e-10
    )
    a = available & readable
    reachable = a & (exposures > 0)
    proposed = reachable & (offered > 0)
    ever = (counts > 0) & available
    # Partition each of six eligible directions, evaluating the receiver first.
    loss = {
        "unreadable": int((available & ~readable).sum()),
        "unexposed": int((a & ~reachable).sum()),
        "neverProposed": int((reachable & ~proposed).sum()),
        "misassigned": int((proposed & (counts == 0)).sum()),
    }
    assert hits["distinct"] + sum(loss.values()) == available.sum()
    return {
        **hits,
        **thinning(counts[a]),
        **loss,
        "positive": int(counts[available].sum()),
        "verified": int(ever.sum()),
        "proposals": int(np.count_nonzero(offered)),
        "eligibleProposals": int(((offered > 0) & available).sum()),
        "repeat": hits["total"] - hits["distinct"],
        "readbackLost": int((ever & ~readable).sum()),
        "coinDistinct": float(null[0]),
        "coinTotal": float(null[1]),
        "shuffledDistinct": float(null[2]),
        "shuffledTotal": float(null[3]),
        "allStatesDistinct": float(mean[0]),
        "allStatesTotal": float(mean[1]),
        "onlyOneHit": int(((counts == 1) & a).sum()),
    }


def pay(src, events, texts, states, truth, ids, receiver, slot, order):
    assert len(order) == 50 and len(set(order)) == 50
    logs = []
    good = []
    for j in order:
        key = int(slot[j])
        t = int(ids[key])
        result = src.ask(j, t)
        positive = result == "yes"
        expected = j < 96 and truth[j] == t and states[t // 2] == "yes"
        assert positive == expected
        size = length = 0
        success = False
        if positive:
            a, v, b = events[t]
            passive = f"Report — {b} was {v} by {a}."
            sent, active, size = src.sent[j]
            assert sent == t and active == f"Report — {a} {v} {b}." and 0 < size <= 8192
            assert passive == texts[200 + key]
            length = len(passive.encode())
            success = events[ids[receiver[key]]] == events[t]
            if success:
                good.append(passive)
        logs.append([int(j), t, result, size, length, bool(success)])
    return logs, len(good), len(set(good))


def panel(root, i, entry, name):
    texts, events, states, ids, truth = block(i)
    assert texts == load(root / f"{i}.json")
    raw = np.fromfile(root / f"{i}.f32", "<f4").reshape(306, -1)
    data = raw[100:200] if name == "former" else np.vstack((raw[210:], raw[196:200]))
    src = source(data, events, states, truth, texts)
    receiver = np.array(entry["receiver"])
    ok = receiver == np.arange(10)
    eligible = np.array([states[t // 2] == "yes" for t in ids])
    reverse = {t: j for j, t in enumerate(ids)}
    local = np.array([reverse.get(t, -1) for t in truth])
    assert eligible.sum() == 6 and (local >= 0).sum() == 80
    design = entry[name]
    logs = {}
    stats = {}
    for arm, (q, role) in ARMS.items():
        slot = np.array(design["slots"][role])
        sel = np.array(design["order"][q][:50])
        record = diagnostic(local, slot, sel, eligible, ok)
        receipts, total, distinct = pay(src, events, texts, states, truth, ids, receiver, slot, sel)
        assert record["distinct"] == distinct and record["total"] == total
        assert record["positive"] == sum(r[2] == "yes" for r in receipts)
        assert all(not r[3] and not r[4] and not r[5] for r in receipts if r[2] != "yes")
        assert record["distinct"] == record["one"] + 2 * record["both"]
        logs[arm] = receipts
        record.update(
            {"packetBytes": sum(r[3] for r in receipts), "textBytes": sum(r[4] for r in receipts)}
        )
        stats[arm] = record
        if arm in ("baseline", "newClaim", "newOrder", "q50", "factorial"):
            for b in (10, 25, 100):
                idx = np.array(design["order"][q][:b])
                assert len(set(idx)) == b
                z = diagnostic(local, slot, idx, eligible, ok)
                record.update({field + str(b): z[field] for field in ("distinct", "total")})
    src.ask.cache_clear()
    evidence = {}
    for key, values in design["slots"].items():
        s = np.array(values)
        correct = local == s
        pair = []
        # Match the two directions by their opening, voice and roster position after prediction.
        obs = {}
        for j, t in enumerate(truth[:96]):
            if t not in reverse:
                continue
            a, _v, b = events[t]
            sentence = texts[100 + j] if name == "former" else texts[210 + j]
            code = (
                t // 2,
                sentence.startswith("By sunset"),
                " was " in sentence,
                sentence.index(a) > sentence.index(b),
            )
            obs.setdefault(code, []).append((int(s[j]), bool(correct[j])))
        assert len(obs) == 40 and all(len(row) == 2 for row in obs.values())
        for (first, a), (second, b) in obs.values():
            pair.append(
                "collapse"
                if first == second
                else "both"
                if a and b
                else "swap"
                if not a and not b
                else "other"
            )
        evidence[key] = {
            "hits": int(correct.sum()),
            "events": int(((local >= 0) & (local // 2 == s // 2)).sum()),
            "possible": int(np.unique(s[local >= 0]).size),
            **Counter(pair),
        }
    return {
        "ceiling": int((eligible & ok).sum()),
        "readable": int(ok.sum()),
        "policies": stats,
        "roles": evidence,
    }, logs


def intervals(delta, draws):
    z = np.asarray(delta)
    lo, hi = np.quantile(z[draws].mean(1), [0.0125, 0.9875])
    return [float(np.mean(z)), float(lo), float(hi)]


def summary(rows, draws, logs):
    def vec(k, metric):
        return np.array([r["policies"][k][metric] for r in rows])

    def diff(k, metric, other="baseline", metric2=None):
        return vec(k, metric) - vec(other, metric2 or metric)

    def paired(z):
        n = int(np.count_nonzero(z))
        lo = (z.sum() - z) / (len(z) - 1)
        return {
            "interval": intervals(z, draws),
            "sum": int(z.sum()),
            "wins": int((z > 0).sum()),
            "ties": len(z) - n,
            "losses": int((z < 0).sum()),
            "nonTieSignP": float(binomtest(int((z > 0).sum()), n).pvalue) if n else 1.0,
            "leaveOneOut": [float(lo.min()), float(lo.max())],
        }

    policies = {}
    for k in ARMS:
        counts = Counter()
        for log in logs:
            counts.update(a[2] for a in log[k])
        assert sum(counts.values()) == 50 * N
        rec = {key: vec(k, key).sum().item() for key in rows[0]["policies"][k]}
        rec["verdicts"] = dict(counts)
        rec["vsValue"] = {
            key: intervals(diff(k, key), draws)
            for key in ("distinct", "total", "both", "verified", "allStatesDistinct")
        }
        rec["vsTransport"] = intervals(diff(k, "distinct", "q50"), draws)
        rec["overChance"] = {
            stat: intervals(diff(k, target, k, stat), draws)
            for target in ("distinct", "total")
            for stat in ("coin" + target.title(), "shuffled" + target.title())
        }
        policies[k] = rec
    changes = {}
    for metric in ("total", "distinct", "verified", "both", "repeat"):
        d = diff("q50", metric)
        c = diff("newClaim", metric)
        r = diff("newOrder", metric)
        changes[metric] = {
            "combined": paired(d),
            "claimFirst": intervals(c, draws),
            "orderFirst": intervals(r, draws),
            "interaction": intervals(d - c - r, draws),
            "claimAverage": intervals((d + c - r) / 2, draws),
            "orderAverage": intervals((d - c + r) / 2, draws),
        }
    changes["thinning"] = {
        str(r): intervals(diff("q50", f"retain{r}"), draws) for r in (1, 2, 4, 6, 8)
    }
    changes["budget"] = {
        str(b): intervals(diff("q50", "distinct" + str(b)), draws) for b in (10, 25, 100)
    }
    roles = {}
    for key in rows[0]["roles"]:
        counts = Counter()
        for z in rows:
            counts.update(z["roles"][key])
        roles[key] = dict(counts)
    delta = changes["distinct"]["combined"]["interval"]
    total = changes["total"]["combined"]["interval"]
    # Any unauthorized emission fails the assertions above, so no such run can pass.
    return {
        "roles": roles,
        "policies": policies,
        "changes": changes,
        "replicated": delta[1] > 0,
        "moreTotal": total[1] > 0,
        "deliveryTarget": total[0] >= 5 and total[1] > 0,
        "ceiling": sum(z["ceiling"] for z in rows),
        "readable": sum(z["readable"] for z in rows),
        "unsafe": 0,
        "upperUnsafeBlock": 1 - 0.05 ** (1 / N),
    }


def audit(root):
    lock = load(D / "blind.json")
    manifest = load(D / "manifest.json")
    assert (
        digest(D / "protocol.json") == lock["protocol"]
        and digest(D / "manifest.json") == lock["manifest"]
    )
    assert digest(root / "plans.json") == lock["plans"]
    plans = load(root / "plans.json")
    assert len(plans) == N
    for i in range(N):
        assert digest(root / f"{i}.f32") == lock["vectors"][str(i)]
        assert digest(root / f"{i}.json") == manifest["text"][str(i)]
    draws = np.random.default_rng(51050).integers(N, size=(50000, N))
    report = {}
    records = {}
    for name in ("former", "names"):
        rows, logs = zip(*(panel(root, i, e, name) for i, e in enumerate(plans)), strict=True)
        save(root / (name + "-receipts.json"), logs)
        report[name] = summary(rows, draws, logs)
        report[name]["receipts"] = digest(root / (name + "-receipts.json"))
        records[name] = rows

    def change(name):
        return np.array(
            [
                b["policies"]["q50"]["distinct"] - b["policies"]["baseline"]["distinct"]
                for b in records[name]
            ]
        )

    report["namesMinusFormer"] = intervals(change("names") - change("former"), draws)
    save(root / "blocks.json", records)
    report["blocks"] = digest(root / "blocks.json")
    return report


if __name__ == "__main__":
    root = Path(sys.argv[1])
    save(root / "results.json", audit(root))
