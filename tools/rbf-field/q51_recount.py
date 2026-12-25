"""Independent primary count using Euclidean keys and per-direction buckets."""

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from q48_data import save
from q48_model import load
from q49_model import matrix
from q51_data import N, block
from q51_model import D
from scipy.spatial.distance import cdist


def interleave(rank, pool, s):
    groups = defaultdict(list)
    for i in sorted(pool, key=rank.__getitem__):
        if s[i] >= 0:
            groups[int(s[i])].append(i)
    return [
        j
        for level in range(len(pool))
        for j in sorted(
            [q[level] for q in groups.values() if level < len(q)], key=rank.__getitem__
        )
    ][:8]


def count(root, N=N, D=D, block=block, start=0):
    totals = np.zeros((2, 2, 2), int)
    verified = np.zeros((2, 2), int)
    signals = np.zeros(3, int)
    hits = np.zeros((2, 2), int)
    spec = load(D / "model.json")
    receipts = load(root / "receipts.json")
    for i in range(start, start + N):
        z = matrix(root, i)
        a = load(root / f"{i}.blind")
        _, events, state, ids, y, first, _ = block(i)
        target = {j: events[y[j]] for j in first if state[y[j] // 2] == "yes"}
        pool = first + [96, 97, 98, 99]
        k = z[:100].reshape(5, 20, 1024)
        rows = z[100:200]
        neutral = k[:, :4].reshape(-1, 1024)
        e = cdist(rows, neutral).argmin(1) // 4
        factorial = k[:, 4:].reshape(5, 2, 2, 4, 1024)
        old = []
        matched = []
        for j in range(len(rows)):
            bank = factorial[e[j]]
            c = cdist(rows[j : j + 1], bank.reshape(16, -1)).reshape(2, 2, 4)
            old.append(2 * e[j] + int(c.min((0, 2)).argmin()))
            # Match voice, construction and roster before choosing either role.
            left = bank[:, 0].reshape(8, 1024)
            right = bank[:, 1].reshape(8, 1024)[np.arange(8) ^ 1]
            choice = ((left + right) @ rows[j]).argmax()
            matched.append(2 * e[j] + int(rows[j] @ (left[choice] - right[choice]) < 0))
        before = cdist(z[242:252], neutral).argmin(1) // 2
        assert before.tolist() == a["read"]["base"]
        s1 = 2 * e + (np.asarray(a["m"][spec["proposal"]][:100]) < 0)
        after = a["read"][spec["receiver"]]
        allslots = [old, s1]
        for arm, v in enumerate(allslots + [matched]):
            signals[arm] += sum(events[ids[v[j]]] == t for j, t in target.items())
        for order, src in enumerate(allslots):
            selected = interleave(a["rank"], pool, src)
            for prop, v in enumerate(allslots):
                label = ["base", "new"][prop] + ("_otherOrder" if order != prop else "")
                log = receipts[i]["primary_" + label]
                assert [r[0] for r in log] == selected
                got = set()
                for j, u, status, size in log:
                    assert v[j] == u
                    fact = events[ids[u]]
                    assert (target.get(j) == fact) == (status == "yes") == (size > 0)
                    if size:
                        got.add(u)
                verified[order, prop] += len(got)
                for read, pred in enumerate((before, after)):
                    totals[order, prop, read] += len(
                        {events[ids[u]] for u in got if pred[u] == u}
                    )
        for a0, v in enumerate(allslots):
            for j, value in target.items():
                hits[a0, int(events[ids[v[j]]] == value)] += 1
    report = load(root / "results.json")["totals"]["primary"]
    for order in range(2):
        for prop in range(2):
            label = ["base", "new"][prop] + ("_otherOrder" if order != prop else "")
            assert verified[order, prop] == report[label]["verified"]
            assert totals[order, prop].tolist() == [
                report[label][key] for key in ["old", "new"]
            ]
    assert signals[:2].tolist() == [report[k]["oriented"] for k in ["base", "new"]]
    assert (hits.sum(1) == 6 * N).all()
    return {
        "eligible": 6 * N,
        "orientationBaseNewMatched": signals.tolist(),
        "verifiedByOrderClaim": verified.tolist(),
        "deliveredByOrderClaimReceiver": totals.tolist(),
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    save(root / "recount.json", count(root))
