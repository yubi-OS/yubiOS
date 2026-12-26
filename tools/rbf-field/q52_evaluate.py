"""Join only sealed schedules. Recheck changed claims. Bootstrap whole families."""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
from coverage_audit import claim
from q45_freeze import Source
from q48_data import digest, save
from q48_model import load
from q51_audit import aggregate
from q52_data import SPLIT, N, block
from q52_freeze import raw
from q52_model import D, Reader, receive, unit
from q52_recount import count


def evaluate(z, blind, i):
    texts, pools, events, states, ids, probes = block(i)
    truth = []
    facts = []
    for j, (s, t, kind, voice, last) in enumerate(probes):
        status = states[t // 2] if t >= 0 else "unknown"
        truth.append(ids.index(t) if status == "yes" else -1)
        facts.append(
            [claim(events[t])]
            if status == "yes"
            else [claim(events[t]), claim(events[t ^ 1])]
            if status == "conflict"
            else [claim(events[0], True)]
            if s.startswith("It is false")
            else []
        )
    logs = {}
    result = {}
    for name, pool in pools.items():
        plans = blind["plans"][name]
        eligible = [j for j in pool if truth[j] >= 0]
        assert (
            len(eligible)
            == len({truth[j] for j in eligible})
            == (3 if name == "oneway" else 6)
        )

        def pay(arm, order, plans=plans, pool=pool, name=name, eligible=eligible):
            selected = plans[order]
            assert len(selected) == len(set(selected)) <= len(pool) // 2
            assert set(selected) <= set(pool)
            source = Source(z[100:158], facts, events)
            guesses = blind["slots"][arm]
            log = []
            for j in selected:
                u = guesses[j]
                assert 0 <= u < len(ids)
                t = ids[u]
                reply = source.ask(j, t)
                assert (reply == "yes") == (u == truth[j])
                size = 0
                if reply == "yes":
                    proof, text, size = source.sent[j]
                    a, v, b = events[t]
                    assert proof == t and text == f"Report — {a} {v} {b}."
                    assert texts[158 + u] == f"Report — {b} was {v} by {a}."
                    assert 0 < size <= 8192
                log.append([j, u, reply, size])
            source.ask.cache_clear()
            logs[name + "/" + arm + "/" + order] = log
            good = {u for _, u, reply, _ in log if reply == "yes"}
            loss = Counter()
            right = 0
            for j in eligible:
                u = guesses[j]
                if u < 0:
                    loss["abstain"] += 1
                elif u // 2 != truth[j] // 2:
                    loss["event"] += 1
                elif u != truth[j]:
                    loss["reversal"] += 1
                else:
                    right += 1
                    if j not in selected:
                        loss["unbought"] += 1
                    elif (
                        blind["read"]["nearest" if arm == "nearest" else "shrink"][u]
                        != u
                    ):
                        loss["readback"] += 1
                    else:
                        loss["delivered"] += 1
            rec = {
                "eligible": len(eligible),
                "oriented": right,
                "checks": len(log),
                "verified": len(good),
                "bytes": sum(v[3] for v in log),
                "loss": dict(loss),
                "status": dict(Counter(r[2] for r in log)),
            }
            for reader, values in blind["read"].items():
                hits = {u for u in good if values[u] == u}
                rec[reader] = len(hits)
                rec[reader + "Both"] = len(hits) - len({u // 2 for u in hits})
            assert loss["delivered"] == rec["nearest" if arm == "nearest" else "shrink"]
            return rec

        r = {a: pay(a, a) for a in blind["slots"]}
        for a, b in [
            ("selector", "nearest"),
            ("nearest", "selector"),
            ("selector", "direct"),
            ("selector", "q48selector"),
        ]:
            r[a + "On" + b] = pay(a, b)
        before = np.asarray(blind["slots"]["nearest"])[eligible]
        after = np.asarray(blind["slots"]["selector"])[eligible]
        good = np.array(truth)[eligible]
        conf = np.array(blind["confidence"])[eligible]
        r["switch"] = {
            "attempted": int((after != before).sum()),
            "repairs": int(((before != good) & (after == good)).sum()),
            "harms": int(((before == good) & (after != good)).sum()),
            "brierSum": float(np.sum((conf - (after == good)) ** 2)),
            "confidenceSum": float(conf.sum()),
        }
        for v in [0, 1]:
            indexes = [j for j in eligible if probes[j][3] == v]
            r["voice" + str(v)] = {"n": len(indexes)}
            for a, s in blind["slots"].items():
                couples = [
                    j
                    for j in indexes
                    if truth[j] % 2 == 0 and truth[j] + 1 in (truth[t] for t in indexes)
                ]
                # Only within-construction pairs with the same roster.
                lookup = {truth[j]: j for j in indexes}
                r["voice" + str(v)][a] = [
                    sum(s[j] == truth[j] for j in indexes),
                    sum(
                        s[j] == truth[j] + 1 and s[lookup[truth[j] + 1]] == truth[j]
                        for j in couples
                    ),
                ]
        result[name] = r
    return result, logs


def summarize(records):
    totals = aggregate(records)
    n = len(records)
    rng = np.random.default_rng(520052)
    counts = np.vstack(
        [rng.multinomial(n, np.ones(n) / n, size=1000) for _ in range(50)]
    )
    gates = {}
    intervals = {}
    for tag, r in totals.items():
        delta = {}
        for key, a, ax, b, bx in [
            ("orientation", "selector", "oriented", "nearest", "oriented"),
            ("delivery", "selector", "shrink", "nearest", "nearest"),
            ("verified", "selector", "verified", "nearest", "verified"),
            ("fixed", "selectorOnnearest", "verified", "nearest", "verified"),
            ("fixedDirect", "selectorOndirect", "verified", "direct", "verified"),
            ("rerank", "selector", "shrink", "selectorOnq48selector", "shrink"),
            ("reader", "nearest", "shrink", "nearest", "nearest"),
            ("oldOrder", "selectorOnnearest", "nearest", "nearest", "nearest"),
            ("versusQ51b", "selector", "shrink", "q51b", "shrink"),
        ]:
            d = np.array([v[tag][a][ax] - v[tag][b][bx] for v in records])
            delta[key] = [
                int(d.sum()),
                *np.quantile(counts @ d, [0.025, 0.975]).tolist(),
            ]
        intervals[tag] = delta
        if tag == "mixed":
            gates.update(
                orientation=delta["orientation"][1] > 0,
                delivery=delta["delivery"][1] > 0
                and delta["delivery"][0] >= 0.03 * r["selector"]["eligible"],
                budget=r["selector"]["checks"] <= r["nearest"]["checks"] <= 8 * n,
            )
        if tag in ["names", "transfer"]:
            lim = r["selector"]["eligible"] * 0.01
            gates[tag] = (
                min(delta["orientation"][0], delta["delivery"][0]) >= -lim
                and r["switch"]["harms"] <= lim
            )
    gates["verifiedOnly"] = all(
        a["status"].get("yes", 0) == a["verified"]
        for panel in totals.values()
        for a in panel.values()
        if "verified" in a
    )
    transfer = all(
        intervals[p][m][0] > 0
        for p in ["transfer", "oneway"]
        for m in ["delivery", "orientation"]
    )
    return {
        "n": n,
        "totals": totals,
        "deltaAnd95": intervals,
        "gates": gates,
        "passed": all(gates.values()),
        "transfer": transfer,
    }


def run(root):
    assert digest(root / "blind.json") == digest(D / "blind.json")
    seal = load(root / "blind.json")
    for p, h in seal["hashes"].items():
        assert digest(D / p) == h
    reports = []
    receipts = []
    returns = []
    groups = []
    for i in range(N):
        path = root / f"{i}.blind"
        assert [digest(root / f"pair{i - i % 2}.f32"), digest(path)] == seal["blocks"][
            str(i)
        ]
        assert load(root / f"{i}.json") == block(i)[0]
        stats, log = evaluate(raw(root, i), load(path), i)
        reports.append(stats)
        receipts.append(log)
        _, _, events, _, ids, _ = block(i)
        pools = [
            {u for j, u, s, b in log[f"mixed/{a}/{a}"] if s == "yes"}
            for a in ["nearest", "selector"]
        ]
        for u in sorted(set.union(*pools)):
            a, v, b = events[ids[u]]
            returns.append(f"Report — {b} was {v} by {a}.")
            groups.append([i, u, u in pools[0], u in pools[1]])
    assert len(set(returns)) == len(returns)
    save(root / "groups.json", groups)
    for j in range(0, len(returns), 240):
        save(root / f"return{j}.json", returns[j : j + 240])
    save(root / "reports.json", reports)
    save(root / "receipts.json", receipts)
    print(len(returns), "unique messages", flush=True)
    for panel, start, stop in [("primary", 0, SPLIT), ("replication", SPLIT, N)]:
        result = summarize(reports[start:stop])
        rec = count(root, start, stop)
        p = result["totals"]["mixed"]
        np.testing.assert_array_equal(
            rec["delivered"], [p["nearest"]["nearest"], p["selector"]["shrink"]]
        )
        for name in ["oriented", "checks", "verified"]:
            np.testing.assert_array_equal(
                rec[name], [p[k][name] for k in ["nearest", "selector"]]
            )
        for a, order in enumerate(["nearest", "selector"]):
            for b, arm in enumerate(["nearest", "selector"]):
                r = p[arm if a == b else arm + "On" + order]
                assert rec["verifiedByOrderClaim"][a][b] == r["verified"]
                assert rec["deliveredByOrderClaimReceiver"][a][b] == [
                    r["nearest"],
                    r["shrink"],
                ]
        result["recount"] = rec
        result["digests"] = {
            f: digest(root / f)
            for f in ["blind.json", "reports.json", "receipts.json", "groups.json"]
        }
        save(root / (panel + ".json"), result)


def retry(root):
    groups = load(root / "groups.json")
    w = Reader(root / "reader.npz").w
    vectors = []
    hashes = {}
    for j in range(0, len(groups), 240):
        f = root / f"return{j}.f32"
        vectors.append(unit(np.fromfile(f, "<f4").reshape(-1, 1024)))
        hashes[j] = [digest(f.with_suffix(".json")), digest(f)]
    counts = np.zeros((2, 2, 2), int)
    changed = []
    cos = []
    for x, (i, u, old, new) in zip(np.vstack(vectors), groups, strict=True):
        z = unit(raw(root, i))
        cos.append(float(x @ z[158 + u]))
        preds = receive(x[None], z[:100].reshape(5, 20, -1), w)
        before = load(root / f"{i}.blind")["read"]
        for a, key in enumerate(["nearest", "shrink"]):
            s = int(preds[a][0])
            if s != before[key][u]:
                changed.append([i, u, key, before[key][u], s, old, new])
            counts[int(i >= SPLIT), :, a] += np.array([old, new]) * (s == u)
    save(
        root / "retry.json",
        {
            "messages": len(groups),
            "minCos": min(cos),
            "counts": counts.tolist(),
            "changes": changed,
            "hashes": hashes,
        },
    )


if __name__ == "__main__":
    (retry if "retry" in sys.argv else run)(Path(sys.argv[1]))
