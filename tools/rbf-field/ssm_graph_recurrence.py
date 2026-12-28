"""G4.7: weighted event partitions on small arbitrary observation graphs.

The vertices are reports in their observed order. Each event is an observed
clique. This is a model of event identity and never a source certificate.
"""

import itertools
import math
from functools import cache

import q57_partition


def _input(n, edges, limit):
    n, weights = q57_partition._validated(n, edges)
    if n > limit:
        raise ValueError(f"at most {limit} reports")
    return n, weights


def support(n, edges):
    """Lexicographic restricted-growth strings, including observed zero edges."""
    n, weights = _input(n, edges, 7)

    def extend(p, groups):
        i = len(p)
        if i == n:
            yield p
            return
        for g in range(groups + 1):
            if all(x != g or (j, i) in weights for j, x in enumerate(p)):
                yield from extend((*p, g), max(groups, g + 1))

    return list(extend((), 0))


def _ratio(a, b):
    try:
        return a / b
    except OverflowError as exc:
        raise ValueError("partition result exceeds float range") from exc


def solve(n, edges, beta=1.0):
    """Compute exact count, max grouping, log Gibbs mass and pair marginals.

    O(3**n + n**2 * 2**n) operations. A missing edge prohibits a join.
    Rewards, including zero or negative observations, are additive within each
    block. Rank ties favor more clusters, then fewer links, then the largest
    anchored subset mask, as in Q57. Inverse temperature changes mass only.
    """
    n, weights = _input(n, edges, 10)
    beta = float(beta)
    if beta < 0 or not math.isfinite(beta):
        raise ValueError("expected a finite nonnegative inverse temperature")
    b, den = beta.as_integer_ratio()
    ratios = {e: w.as_integer_ratio() for e, w in weights.items()}
    scale = max((d for _, d in ratios.values()), default=1)
    exact = {e: a * (scale // d) for e, (a, d) in ratios.items()}
    unit = den * scale
    whole = (1 << n) - 1
    blocks = {}
    for mask in range(1, whole + 1):
        vertices = tuple(i for i in range(n) if mask & (1 << i))
        pairs = tuple(itertools.combinations(vertices, 2))
        if all(e in exact for e in pairs):
            blocks[mask] = sum(exact[e] for e in pairs), pairs

    def relative(gap):
        # Gap and all mode comparisons are exact integers, even above 2**53.
        num = b * gap
        return -math.inf if num < -800 * unit else num / unit

    @cache
    def state(mask):
        # Return count, rank, first block, and log mass relative to best.
        if not mask:
            return 1, (0, 0, 0), 0, 0.0
        anchor = mask & -mask
        optional = sub = mask ^ anchor
        total, terms = 0, []
        best, winner = None, 0
        while True:
            group = anchor | sub
            if group in blocks:
                score, links = blocks[group]
                count, (value, groups, penalty), _, excess = state(mask ^ group)
                total += count
                rank = (value + score, groups + 1, penalty - len(links))
                terms.append((rank[0], excess))
                if best is None or rank > best:
                    best, winner = rank, group
            if not sub:
                break
            sub = (sub - 1) & optional
        mass = math.fsum(math.exp(relative(v - best[0]) + t) for v, t in terms)
        return total, best, winner, math.log(mass)

    count, (optimum, groups, _), _, excess = state(whole)
    labels = [-1] * n
    mask = whole
    for g in range(groups):
        clique = state(mask)[2]
        for i in range(n):
            if clique & (1 << i):
                labels[i] = g
        mask ^= clique
    # The event containing i and j is unique. Sum over possible whole blocks,
    # never over chains of local pair links. The complement need not be connected.
    contributions = {e: [] for e in weights}
    for block, (value, pairs) in blocks.items():
        if not pairs:
            continue
        _, (best_rest, _, _), _, rest = state(whole ^ block)
        p = math.exp(relative(value + best_rest - optimum) + rest - excess)
        for e in pairs:
            contributions[e].append(p)
    join = [[float(i == j) for j in range(n)] for i in range(n)]
    for (i, j), terms in contributions.items():
        join[i][j] = join[j][i] = min(1.0, math.fsum(terms))
    state.cache_clear()
    return {
        "count": count,
        "best": _ratio(optimum, scale),
        "labels": labels,
        "log_Z": _ratio(optimum * b, unit) + excess,
        "join": join,
    }


def _graph_controls():
    # All labelled five-vertex graphs. The independent oracle generates strings
    # left to right instead of removing blocks from the remaining vertex set.
    from ssm_recurrence import path

    pairs = list(itertools.combinations(range(5), 2))
    tests = 0
    max_delta = 0.0
    for code in range(1 << len(pairs)):
        edges = {
            pair: (j * 13 + code) % 7 - 3
            for j, pair in enumerate(pairs)
            if code & (1 << j)
        }
        labels = support(5, edges)
        scores = [sum(w for (i, j), w in edges.items() if p[i] == p[j]) for p in labels]
        old, _ = q57_partition.partition(5, edges)
        for beta in (0, 1, 4):
            obs = solve(5, edges, beta)
            if (
                obs["count"] != len(labels)
                or obs["best"] != max(scores)
                or obs["labels"] != old
                or scores[labels.index(tuple(obs["labels"]))] != max(scores)
            ):
                raise AssertionError("graph optimum or support mismatch")
            mass = [math.exp(beta * x) for x in scores]
            total = math.fsum(mass)
            max_delta = max(max_delta, abs(obs["log_Z"] - math.log(total)))
            for i, j in pairs:
                joint = math.fsum(
                    w for w, p in zip(mass, labels, strict=True) if p[i] == p[j]
                )
                max_delta = max(max_delta, abs(obs["join"][i][j] - joint / total))
            tests += 1
    for n in range(1, 11):
        rewards = [(5 * i + n) % 7 - 2 for i in range(n - 1)]
        graph = solve(n, {(i, i + 1): s for i, s in enumerate(rewards)})
        line = path(n, rewards)
        if any(graph[k] != line[k] for k in ("labels", "best", "count")):
            raise AssertionError("path optimum")
        max_delta = max(max_delta, abs(graph["log_Z"] - line["log_Z"]))
        for i, p in enumerate(line["join"]):
            max_delta = max(max_delta, abs(graph["join"][i][i + 1] - p))
    if max_delta > 1e-11:
        raise AssertionError("weighted partition discrepancy")
    cycle = {(i, i + 1): w for i, w in enumerate((3, 4, 3, 1, 1, 1, 1, 1))}
    cycle[0, 8] = 1
    old, diag = q57_partition.partition(9, cycle)
    optimum = solve(9, cycle)
    return {
        "five_vertex_graphs": 1 << len(pairs),
        "checks_at_beta_0_1_4": tests,
        "path_cases": 10,
        "max_abs_error": max_delta,
        "weighted_cycle": {
            "edges": [[i, j, w] for (i, j), w in cycle.items()],
            "fallback": old,
            "fallback_score": diag["objective"],
            "count": optimum["count"],
            "best": optimum["best"],
            "labels": optimum["labels"],
        },
    }


def _prose():
    """Retrospective Q57 controlled source diagnostic, no prior embeddings.

    Split only by the two names visible in the sentence, retaining ambiguous
    and conflicting reports as competitors. Use Q57 scorable identities only
    for training and outcome checks. No family identifiers enter the scorer.
    """
    import hashlib
    import json
    import re
    from collections import Counter, defaultdict

    import q57_data
    from q57_gain import logistic, predict

    worlds = q57_data.generate()
    payload = (
        json.dumps(worlds, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n"
    )
    digest = hashlib.sha256(payload.encode()).hexdigest()
    if digest != "7530837b9d0b5147e5974d846c1cb22e663e748c69e6caba9d743b86bcdb0396":
        raise ValueError("Q57 corpus changed")
    names = set(q57_data.PEOPLE)

    def groups(split):
        for pool in worlds[split]:
            roster = defaultdict(list)
            for r in pool:
                key = tuple(sorted(set(re.findall(r"\w+", r["text"])) & names))
                if len(key) != 2:
                    raise ValueError("unrecognized participant pair")
                roster[key].append(r)
            yield from roster.values()

    def features(a, b, arm):
        def words(r):
            return set(re.findall(r"\w+", r["text"].lower()))

        x, y = words(a), words(b)
        tokens = [len(x & y) / len(x | y), int(a["text"] == b["text"])]
        if arm == "words":
            return tokens
        observed = bool(a["time"] and b["time"])
        return [*tokens, int(observed and (arm == "common" or a["time"] == b["time"]))]

    def judged(a, b):
        return all(r["family"] not in ("dispute", "hidden") for r in (a, b))

    def examples(arm):
        return [
            (features(a, b, arm), a["event"] == b["event"])
            for group in groups("reference")
            for a, b in itertools.combinations(group, 2)
            if judged(a, b)
        ]

    fit = {arm: logistic(examples(arm)) for arm in ("words", "clock")}
    results = {"sha256": digest, "fit": fit}
    for split in ("test", "replica"):
        pools = list(groups(split))
        rows = [
            (g, i, j)
            for g in pools
            for i, j in itertools.combinations(range(len(g)), 2)
            if judged(g[i], g[j])
        ]
        total = math.comb(12, 2) * len(worlds[split])
        positives = sum(g[i]["event"] == g[j]["event"] for g, i, j in rows)
        projected = [r for pool in pools for r in pool if judged(r, r)]
        label_count = Counter(r["event"] for r in projected)
        if (
            sum(math.comb(m, 2) for m in label_count.values()) != positives
            or positives != 200
        ):
            raise ValueError("cross-dyad positive or changed Q57 labels")
        out = {
            "reports": sum(map(len, pools)),
            "dyads": len(pools),
            "dyad_size": {
                str(k): v for k, v in sorted(Counter(map(len, pools)).items())
            },
            "judged_reports": len(projected),
            "possible_pairs_in_pool": total,
            "scored_within_dyad": len(rows),
            "positive_pairs": positives,
        }
        for arm in ("words", "clock", "common"):
            counters = Counter()
            losses = {k: [] for k in ("local", "partition", "argmax")}
            fit_key = "words" if arm == "words" else "clock"
            for group in pools:
                n = len(group)
                edges = {
                    (i, j): predict(fit[fit_key], features(group[i], group[j], arm))
                    for i, j in itertools.combinations(range(n), 2)
                }
                r = solve(n, edges)
                old, diag = q57_partition.partition(n, edges)
                counters["fallback"] += int(diag["fallback_components"] > 0)
                counters["map_changed"] += int(old != r["labels"])
                exact = True
                for (i, j), s in edges.items():
                    a, b = group[i], group[j]
                    if not judged(a, b):
                        continue
                    target = a["event"] == b["event"]
                    local = 1 / (1 + math.exp(-s))
                    mass = r["join"][i][j]
                    hard = r["labels"][i] == r["labels"][j]
                    for key, prob in (
                        ("local", local),
                        ("partition", mass),
                        ("argmax", float(hard)),
                    ):
                        losses[key].append((prob - target) ** 2)
                        counters[key + "_tp"] += int(prob > 0.5 and target)
                        counters[key + "_fp"] += int(prob > 0.5 and not target)
                    counters["changed_vs_local"] += int((s > 0) != hard)
                    exact &= hard == target
                if any(judged(a, b) for a, b in itertools.combinations(group, 2)):
                    counters["scored_dyads"] += 1
                    counters["exact_dyads"] += int(exact)
            out[arm] = {
                **counters,
                "brier": {k: math.fsum(v) / len(v) for k, v in losses.items()},
            }
        results[split] = out
    return results


def run():
    return {"controls": _graph_controls(), "archive": _prose()}
