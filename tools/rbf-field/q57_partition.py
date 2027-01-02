"""Q57 consistency checks for unpaired streams.

Identity and reported-role parity are distinct graphs. Neither one certifies
uniqueness of an occurrence or licenses a negative claim in the ledger.
"""

import math
from functools import cache
from itertools import combinations
from operator import index

EXACT_LIMIT = 8


def _validated(n, edges):
    size = index(n)
    if size < 0:
        raise ValueError("negative mention count")
    weights = {}
    for (i, j), value in edges.items():
        i, j = index(i), index(j)
        if not 0 <= i < j < size:
            raise ValueError("edge must satisfy 0 <= i < j < n")
        weight = float(value)
        if not math.isfinite(weight):
            raise ValueError("expected finite edge weights")
        weights[i, j] = weight
    return size, weights


def _components(n, weights):
    # Any cluster spanning two components can be split without losing score:
    # every edge across components is nonpositive or missing.
    adj = [[] for _ in range(n)]
    for (i, j), weight in weights.items():
        if weight > 0:
            adj[i].append(j)
            adj[j].append(i)
    seen = set()
    for start in range(n):
        if start in seen:
            continue
        seen.add(start)
        block = [start]
        for i in block:
            for j in adj[i]:
                if j not in seen:
                    seen.add(j)
                    block.append(j)
        yield tuple(sorted(block))


def _exact(block, weights):
    """Subset DP. A cluster containing the first remaining vertex occurs once."""
    # All binary floats have power-of-two denominators. Compare integer
    # objectives at one common denominator to avoid roundoff breaking ties.
    ratios = {
        e: weights[e].as_integer_ratio() for e in combinations(block, 2) if e in weights
    }
    scale = max((d for _, d in ratios.values()), default=1)
    scores = {e: num * (scale // den) for e, (num, den) in ratios.items()}
    whole = (1 << len(block)) - 1
    feasible = {}
    for mask in range(1, whole + 1):
        group = tuple(v for i, v in enumerate(block) if mask & (1 << i))
        edges = list(combinations(group, 2))
        if all(e in scores for e in edges):
            feasible[mask] = (sum(scores[e] for e in edges), len(edges), group)

    @cache
    def best(mask):
        if not mask:
            return (0, 0, 0), ()
        anchor = mask & -mask
        optional = mask ^ anchor
        sub = optional
        winner = None
        while True:
            selected = sub | anchor
            if selected in feasible:
                value, count, members = feasible[selected]
                (total, groups, penalty), rest = best(mask ^ selected)
                rank = (total + value, groups + 1, penalty - count)
                if winner is None or rank > winner[0]:
                    winner = rank, (members, *rest)
            if sub == 0:
                return winner
            sub = (sub - 1) & optional

    return best(whole)[1]


def _conservative(block, weights):
    """Agglomerate by maximum gain, requiring every cross edge positive."""
    groups = [(v,) for v in block]
    while True:
        winner, gain = None, 0.0
        for i, j in combinations(range(len(groups)), 2):
            cross = [
                weights.get((min(u, v), max(u, v)), 0.0)
                for u in groups[i]
                for v in groups[j]
            ]
            if min(cross) > 0 and (score := math.fsum(cross)) > gain:
                winner, gain = (i, j), score
        if winner is None:
            return groups
        i, j = winner
        groups[i] = tuple(sorted(groups[i] + groups.pop(j)))


def partition(n, edges):
    """Maximize summed within-cluster log odds over complete observed blocks.

    Edges are keyed by distinct ordered indices i < j. Omitted edges forbid a
    merge. Negative observed edges are costs, not hard prohibitions. The exact
    solver prefers more clusters, then fewer joined pairs, on ties. Large
    components use a conservative approximation and are counted separately.
    """
    n, weights = _validated(n, edges)
    components = list(_components(n, weights))
    groups = []
    exact = 0
    for block in components:
        if len(block) <= EXACT_LIMIT:
            exact += 1
            groups.extend(_exact(block, weights))
        else:
            groups.extend(_conservative(block, weights))
    labels = [None] * n
    for label, group in enumerate(sorted(groups)):
        for i in group:
            labels[i] = label
    inside = [weight for (i, j), weight in weights.items() if labels[i] == labels[j]]
    return labels, {
        "objective": math.fsum(inside),
        "exact_components": exact,
        "fallback_components": len(components) - exact,
        "largest_component": max(map(len, components), default=0),
        "clusters": len(groups),
        "linked_pairs": len(inside),
    }


def parity_conflict(n, edges):
    """True iff no assignment of signs d can satisfy every d_i d_j = edge."""
    n, signs = _validated(n, edges)
    adj = [[] for _ in range(n)]
    for (i, j), sign in signs.items():
        if sign not in (-1.0, 1.0):
            raise ValueError("parity must be +1 or -1")
        adj[i].append((j, sign))
        adj[j].append((i, sign))
    assigned = [0] * n
    for start in range(n):
        if assigned[start]:
            continue
        assigned[start] = 1
        todo = [start]
        while todo:
            i = todo.pop()
            for j, sign in adj[i]:
                direction = assigned[i] * sign
                if not assigned[j]:
                    assigned[j] = direction
                    todo.append(j)
                elif assigned[j] != direction:
                    return True
    return False
