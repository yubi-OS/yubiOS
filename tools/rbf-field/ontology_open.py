"""Reference-only cap geometry, edge insertion and open-world stopping."""

from collections import defaultdict
from functools import lru_cache
import numpy as np
from scipy.special import softmax
from scipy.spatial.distance import pdist
from integration_data import unit, chart, kernel, known, get, save, c, occupations


def ancestors(parents):
    @lru_cache(None)
    def chain(t):
        return frozenset({t}).union(*(chain(v) for v in parents.get(t, ())))

    return chain


def fisher(x, ref, y):
    labels = np.unique(y[ref])
    centers = np.stack([x[ref[y[ref] == k]].mean(0) for k in labels])
    within = x[ref] - centers[np.searchsorted(labels, y[ref])]
    a = (centers - centers.mean(0)).T
    # Dual within-class ridge inverse followed by the between-class span.
    w = a - within.T @ np.linalg.solve(
        within @ within.T + 0.1 * np.eye(len(ref)), within @ a
    )
    u = np.linalg.svd(w, full_matrices=False)[0][:, : len(labels) - 1]
    return unit((x - x[ref].mean(0)) @ u)


def deregister(x, source, ref):
    mu = x[ref].mean(0)
    result = x.copy()
    for s in set(source):
        idx = ref[source[ref] == s]
        if len(idx):
            result[source == s] += mu - x[idx].mean(0)
    return unit(result)


def quantile(scores, alpha):
    a = np.sort(scores)
    k = int(np.ceil((len(a) + 1) * (1 - alpha)))
    return np.inf if k > len(a) else float(a[k - 1])


def membership(K, ref, ids, chain):
    groups = defaultdict(list)
    for i in ref:
        for p in chain(ids[i]):
            groups[p].append(i)
    names = sorted(groups)
    w = np.zeros((len(names), len(ref)))
    for j, i in enumerate(ref):
        for t in chain(ids[i]):
            w[names.index(t), j] = 1 / len(groups[t])
    rho = np.sqrt(((w @ K[np.ix_(ref, ref)]) * w).sum(1)).clip(0, 1)
    sim = (K[:, ref] @ w.T / rho).clip(-1, 1)
    return names, rho, sim


def edge_features(K, ref, ids, parents):
    chain = ancestors(parents)
    names, rho, sim = membership(K, ref, ids, chain)
    # Candidate positions on the reference-induced DAG. Leaf and internal edges.
    idx = {p: i for i, p in enumerate(names)}
    candidates = [(p, None) for p in names] + [
        (p, v) for v in names for p in parents.get(v, []) if p in idx
    ]
    a = np.array([idx[p] for p, v in candidates])
    b = np.array([idx[v or p] for p, v in candidates])
    angle = np.arccos(sim)
    radius = np.arccos(rho)
    depth = np.array([len(chain(p)) for p in names])

    def features(i):
        margin = radius[a] - angle[i, a]
        return np.column_stack(
            [
                sim[i, a],
                margin,
                rho[a],
                sim[i, b],
                rho[b] / rho[a],
                depth[a] / 6,
                a == b,
                margin >= 0,
            ]
        )

    return candidates, features


def contract(parents, hidden):
    def surviving(p):
        if p not in hidden:
            return {p}
        return set().union(*(surviving(a) for a in parents.get(p, [])))

    graph = {
        k: sorted(set().union(*(surviving(p) for p in v)))
        for k, v in parents.items()
        if k not in hidden
    }
    return graph, surviving


def edge_model(K, train, ids, parents):
    # Hide complete nodes including incident edges. Reconnect children to retained parents.
    xx = np.eye(8) * 0.1
    xy = np.zeros(8)
    for part in np.array_split(train, 4):
        hidden = {ids[i] for i in part}

        graph, surviving = contract(parents, hidden)
        edges, features = edge_features(K, np.setdiff1d(train, part), ids, graph)
        for i in part:
            name = ids[i]
            truep = set().union(*(surviving(p) for p in parents[name]))
            children = {
                v for v, ps in parents.items() if name in ps and v not in hidden
            }
            direct = {v for p, v in edges if p in truep and v in children}
            mask = np.array(
                [
                    p in truep and (v in direct if direct else v is None)
                    for p, v in edges
                ]
            )
            if not mask.any():
                continue
            f = features(i)
            delta = f[mask].mean(0) - f[~mask]
            xx += delta.T @ delta / len(delta)
            xy += delta.mean(0)
    return np.linalg.solve(xx, xy)


def open_set(K, ref, test, ids, parents, alpha=0.1):
    chain = ancestors(parents)
    # A held calibration slice fixes a reserve and a simultaneous ancestor threshold.
    train, cal = ref[len(ref) // 4 :], ref[: len(ref) // 4]
    graph, _ = contract(parents, {ids[i] for i in np.r_[test, cal]})
    visible = ancestors(graph)
    names, rho, sim = membership(K, train, ids, visible)
    edge, features = edge_features(K, train, ids, graph)
    coef = edge_model(K, train, ids, graph)
    candidates = [p for p in names if p != "Thing"]
    # Normalized reference mass. Count a descendant only once per ancestor.
    inc = np.array([[p in visible(ids[j]) for p in candidates] for j in train], float)
    Z = K[:, train] ** 4
    bg = float(np.quantile(np.partition(Z[train], -2, axis=1)[:, -2], 0.1))
    denom = Z.sum(1) + bg
    mass = (Z @ inc) / denom[:, None]
    novel = bg / denom
    np.testing.assert_allclose(Z.sum(1) / denom + novel, 1)
    # Each decision uses the combination of ancestor mass, concentration and cap margin.
    pos = [names.index(p) for p in candidates]
    margin = np.arccos(rho[pos]) - np.arccos(sim[:, pos])
    support = mass * (1 + np.tanh(4 * margin)) / 2
    truth = lambda i: chain(ids[i]) - {ids[i], "Thing"}
    # Calibrate maximum false ancestor support over *all* nodes, avoiding depth leakage.
    maximum = [
        max([v for v, p in zip(support[i], candidates) if p not in truth(i)], default=0)
        for i in cal
    ]
    tau = quantile(maximum, alpha)
    stats = defaultdict(float)
    for i in test:
        selected = {p for p, s in zip(candidates, support[i]) if s > tau}
        pred = set().union(*(visible(p) for p in selected)) - {"Thing"}
        gold = truth(i)
        # Climb from the highest weight reference along every surviving parent branch.
        seed = ids[train[Z[i].argmax()]]
        climb = {
            p
            for p, z in zip(candidates, mass[i])
            if p in visible(seed) and z >= 1 - alpha
        }
        stats["massCoverage"] += bool(climb)
        stats["massFalseAncestor"] += bool(climb - gold)
        stats["massF1"] += 2 * len(climb & gold) / max(1, len(climb) + len(gold))
        stats["coverage"] += bool(pred)
        stats["falseAncestor"] += bool(pred - gold)
        stats["exactSet"] += pred == gold
        stats["ancestorF1"] += 2 * len(pred & gold) / max(1, len(pred) + len(gold))
        stats["unsupported"] += bool(gold - set(names))
        p, v = edge[np.argmax(features(i) @ coef)]
        stats["parent"] += p in parents[ids[i]]
        stats["splitProposals"] += v is not None
        stats["correctSplit"] += (
            v is not None and p in parents[ids[i]] and ids[i] in parents.get(v, [])
        )
        if len(parents[ids[i]]) > 1:
            stats["multi"] += 1
            stats["multiF1"] += 2 * len(pred & gold) / max(1, len(pred) + len(gold))
    stats["multiF1"] /= max(1, stats["multi"])
    stats["ancestorF1"] /= len(test)
    stats["massF1"] /= len(test)
    return dict(
        stats,
        threshold=tau,
        reserve=bg,
        meanNovel=novel[test].mean(),
        calibration=len(cal),
    )


def missing(reverse):
    x, code, bits, ref, held = occupations(reverse)
    x = unit(x.astype(float))
    labels = np.array([v[:5] for v in code])
    major = np.array([v[:2] for v in code])
    if set(labels[ref]) & set(labels[held]):
        raise ValueError("overlapping broad groups")
    # Estimate rejection on known repeated groups without fitting on evaluation scores.
    K = kernel(x, ref)
    known = []
    for i in ref:
        other = ref[(ref != i) & (labels[ref] == labels[i])]
        if len(other):
            known.append(1 - K[i, other].max())
    cutoff = 1 - quantile(known, 0.1)
    out = []
    for i in held:
        g = ref[K[i, ref].argmax()]
        candidates = ref[major[ref] == major[g]]
        groups = np.unique(labels[candidates])
        z = np.array([K[i, candidates[labels[candidates] == v]].mean() for v in groups])
        # At this major node the background likelihood competes with each child.
        p = np.r_[z, cutoff] / (z.sum() + cutoff)
        out.append((p.argmax() == len(z), major[g] == major[i], p[-1]))
    reject, correct, novel = np.asarray(out).T
    return dict(
        n=len(held),
        background=cutoff,
        novelWins=reject.sum(),
        majorCorrect=correct.sum(),
        correctFallback=(reject * correct).sum(),
        meanReserve=novel.mean(),
        calibration=len(known),
    )


def main():
    rows, x, ref, test = c.bank()
    ids = [v["term"] for v in rows]
    parents = get("integration/parents.json")
    paths = get("live-schema-readout.json")["readout"]["paths"]
    y = np.array([v["family"] for v in rows])
    x = unit(x.astype(float))
    results = {}
    for key, v in [
        ("native", x),
        ("lens", chart(x, ref)),
        ("zca", chart(x, ref, True)),
        ("fisher", fisher(x, ref, y)),
    ]:
        K = kernel(v, ref)
        N = np.stack([(y[ref] == t).astype(float) for t in np.unique(y[ref])], axis=1)
        q = softmax(
            32
            * np.median(pdist(x[ref], "sqeuclidean"))
            / np.median(pdist(v[ref], "sqeuclidean"))
            * v[test]
            @ v[ref].T,
            axis=1,
        )
        endpoint = softmax(16 * np.log(np.maximum(q, 1e-300)), axis=1)
        results[key] = dict(
            matchedFamily512=(
                np.unique(y[ref])[(endpoint @ N).argmax(1)] == y[test]
            ).sum(),
            knownDepth=known(K, paths, ref, test),
            matchedFamily=(np.unique(y[ref])[(q @ N).argmax(1)] == y[test]).sum(),
        )
        # Fisher uses labels, so it cannot reuse a projector fitted on the calibration rows.
        inner = ref[len(ref) // 4 :]
        if key == "fisher":
            v = fisher(x, inner, y)
        elif key != "native":
            v = chart(x, inner, key == "zca")
        results[key]["unknownDepth"] = open_set(
            kernel(v, inner), ref, test, ids, parents
        )
    results["multipleParents"] = sum(len(parents[t]) > 1 for t in ids)
    results["openOccupation"] = [missing(r) for r in (False, True)]
    save("ontology.json", results)


if __name__ == "__main__":
    main()
