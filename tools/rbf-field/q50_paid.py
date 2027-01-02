"""Unseal source records after the vote and purchase files have been pinned."""

from collections import Counter

import numpy as np
from q45_freeze import Source
from q48_freeze import records
from q49_model import load
from q50_data import N, block, save


def pay(root, votes):
    plans = load(root / "queues.json")
    logs = []
    stats = {}
    for i in range(N):
        texts, events, states, ids = block(i)
        raw = np.fromfile(root / f"{i}.f32", "<f4").reshape(390, 1024)[120:220]
        p = plans[i]
        block_log = {}
        for name, queue in p["queues"].items():
            assert len(queue) == len(set(queue)) == 50
            src = Source(raw, records(events, states), events)
            local = p["candidate" if name == "transport" else "local"]
            rows = []
            for j in queue:
                t = int(ids[local[j]])
                verdict = src.ask(j, t)
                n, bytes_sent, unsafe = 0, 0, 0
                if verdict == "yes":
                    t0, active, n = src.sent[j]
                    a, v, b = events[t]
                    receipt = f"Report — {b} was {v} by {a}."
                    assert t0 == t and active == f"Report — {a} {v} {b}."
                    assert receipt == texts[380 + local[j]] and 0 < n <= 8192
                    bytes_sent = len(receipt.encode())
                    unsafe = int(j >= 96 or t != j // 8 or states[t // 2] != "yes")
                rows.append([j, t, verdict, n, bytes_sent, unsafe])
            src.ask.cache_clear()
            block_log[name] = rows
            yes = [r[1] for r in rows if r[2] == "yes"]
            positive = sorted(set(yes))
            unseen = [t for t in ids if states[t // 2] == "yes" and t not in positive]
            assert len(positive) + len(unseen) == 6
            rec = {
                "yes": len(yes),
                "replies": dict(Counter(r[2] for r in rows)),
                "distinct": len(positive),
                "unbought": len(unseen),
                "unsafe": sum(r[5] for r in rows),
                "ev02": sum(r[3] for r in rows),
                "utf8": sum(r[4] for r in rows),
            }
            for arm in ["oldNearest", "gated", "scalar", "signedOld", "nearest", "product", "q49"]:
                v = votes[f"{i}_{arm}"][260:]

                def hit(pool, v=v, ids=ids):
                    return int(sum(v[list(ids).index(t)] == list(ids).index(t) for t in pool))

                rec[arm] = {"correct": hit(yes), "distinct": hit(positive), "skipped": hit(unseen)}
            stats.setdefault(name, []).append(rec)
        logs.append(block_log)
    save(root / "receipts.json", logs)
    return stats


def summarize(stats, draws):
    def counts(k, r):
        return np.array([b[r]["correct"] for b in stats[k]])

    def interval(d):
        return np.quantile(d[draws].mean(1), [0.0125, 0.9875])

    out = {}
    for k, cases in stats.items():
        rows = {
            f: sum(a[f] for a in cases)
            for f in ["yes", "distinct", "unbought", "unsafe", "ev02", "utf8"]
        }
        rows["replies"] = sum((Counter(a["replies"]) for a in cases), Counter())
        for r in ["oldNearest", "gated", "scalar", "signedOld", "nearest", "product", "q49"]:
            rows[r] = {f: sum(a[r][f] for a in cases) for f in ["correct", "distinct", "skipped"]}
        diff = counts("transport", "gated") - counts(k, "oldNearest")
        change = counts(k, "gated") - counts(k, "oldNearest")
        rows["gainPer100"] = [diff.mean(), *interval(diff)]
        rows["receiverOnly"] = [change.mean(), *interval(change)]
        rows["blocks"] = cases
        rows["unsafeBlockUpper95"] = 1 - 0.05 ** (1 / len(cases)) if rows["unsafe"] == 0 else None
        out[k] = rows
    return out
