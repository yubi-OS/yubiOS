"""Head-specific split-risk, ontology reserve, multi-parent and source controls."""

import numpy as np
from collections import Counter
from itertools import combinations
from pathlib import Path
import json, sys
from integration_data import c, chart, kernel, get, unit, occupations
from ontology_open import ancestors, contract, quantile, deregister
from evidence_policy import Model, Session, threshold
from ordered_reader import output


def selective(reverse):
    x, codes, z, ref, test = occupations(reverse)
    x = unit(x.astype(float))
    groups = np.array([s[:5] for s in codes])
    extra = set(sorted(set(groups[ref]))[::4])
    cal = np.array([i for i in ref if groups[i] in extra])
    train = np.setdiff1d(ref, cal)
    m = Model(x[train], codes[train], z[train])

    def solve(i, p, price):
        s = Session(m, p, False)
        while not s.done and len(s.seen) < 22 and (s.verify or s.gain > price):
            j = s.next
            s.buy(j, z[i, j])
        return s

    out = []
    for price in (0.0, 0.05, 0.2, 0.5):
        fixed = []
        for i, p in zip(cal, m.priors(x[cal])):
            s = solve(i, p, price)
            fixed.append(
                (
                    groups[i],
                    s.score if s.done else -np.inf,
                    s.done and m.classes[s.initial] == codes[i][:2],
                )
            )
        tau = threshold(fixed)
        loss = set()
        checks = correct = 0
        for i, p in zip(test, m.priors(x[test])):
            s = solve(i, p, price)
            checks += len(s.seen)
            ok = m.classes[s.final(tau)] == codes[i][:2]
            correct += int(ok)
            if not ok and m.classes[s.initial] == codes[i][:2]:
                loss.add(groups[i])
        out.append(
            dict(
                price=price,
                checks=checks,
                correct=correct,
                groups=len(set(groups[test])),
                harms=len(loss),
                calibrationGroups=len(extra),
                threshold=float(tau) if np.isfinite(tau) else None,
            )
        )
    return out


def nodes():
    rows, x, ref, held = c.bank()
    ids = [r["term"] for r in rows]
    P = get("integration/parents.json")
    train = ref[101:]
    cal = ref[:101]
    G, _ = contract(P, {ids[i] for i in np.r_[cal, held]})
    path = ancestors(G)
    truth = ancestors(P)
    K = kernel(chart(c.unit(x), train), train)
    cuts = {}
    distribution = {}
    for p in sorted(G):
        children = [a for a in G if p in G[a]]
        indices = [[j for j in train if a in path(ids[j])] for a in children]
        indices = [ii for ii in indices if ii]
        if not indices:
            continue
        support = []
        for ii in indices:
            z = K[:, ii].copy()
            z[ii, np.arange(len(ii))] = 0
            support.append(
                z.sum(1) / np.maximum(1, len(ii) - np.isin(np.arange(len(x)), ii))
            )
        Z = np.stack(support, 1)
        # Reserve lies at the lower reference tail for locally supported calibration paths.
        vals = [
            Z[i].max()
            for i in cal
            if any(ids[j] in truth(ids[i]) for ii in indices for j in ii)
        ]
        if len(vals) >= 10:
            b = max(1e-12, 1 - quantile(1 - np.array(vals), 0.1))
            method = "local"
        else:
            b = max(1e-12, float(np.quantile(Z[train].max(1), 0.10)))
            method = "shrink"
        mass = np.c_[Z, np.full(len(x), b)]
        mass /= mass.sum(1, keepdims=True)
        np.testing.assert_allclose(mass.sum(1), 1)
        cuts[p] = method
        distribution[p] = (
            [
                a
                for a, ii in zip(
                    children,
                    [[j for j in train if a in path(ids[j])] for a in children],
                )
                if ii
            ],
            mass,
        )

    def predict(i):
        p = "Thing"
        seen = set()
        while p in distribution:
            options, z = distribution[p]
            j = int(z[i].argmax())
            if j == len(options):
                break
            p = options[j]
            if p in seen:
                raise ValueError("cycle")
            seen.add(p)
        return p

    # Average unit-edge tree transport cost of parent distributions over parent choices.
    rng = np.random.default_rng(342)
    chosen = [predict(i) for i in held]
    costs = []
    for _ in range(16):
        tree = {v: [rng.choice(P[v])] if P[v] else [] for v in sorted(P)}
        up = ancestors(tree)
        costs.append(
            np.mean(
                [
                    np.mean([len(up(v) ^ up(t)) for t in P[ids[i]]])
                    for v, i in zip(chosen, held)
                ]
            )
        )
    return dict(
        nodes=dict(Counter(cuts.values())),
        n=len(held),
        nonroot=sum(t != "Thing" for t in chosen),
        direct=sum(p in P[ids[i]] for p, i in zip(chosen, held)),
        invalid=sum(p not in truth(ids[i]) for p, i in zip(chosen, held)),
        treeDistance=float(np.mean(costs)),
    )


def source(w):
    a = json.loads((w / "onto.json").read_text())
    x = c.unit(np.fromfile(w / "onto.f32", "<f4").reshape(-1, 1024))
    v = np.asarray(a["vocab"])
    y = np.asarray(a["concept"])
    results = {}
    for s in sorted(set(v)):
        ref = np.flatnonzero(v != s)
        idx = [i for i in np.where(v == s)[0] if y[i] and y[i] in y[ref]]
        if not idx:
            continue
        r = ref[y[ref] != None]
        results[s] = [len(idx)] + [
            int(sum(y[r[(z[idx] @ z[r].T).argmax(1)]] == y[idx]))
            for z in (x, chart(x, ref), chart(deregister(x, v, ref), ref))
        ]
    return results


if __name__ == "__main__":
    output(
        Path(sys.argv[2]),
        dict(
            nodes=nodes(),
            sources=source(Path(sys.argv[1])),
            separateQueues=[selective(v) for v in (False, True)],
        ),
    )
