"""Independent evaluator over the frozen public files. No imports from the study."""

import collections
import itertools
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/constants/transfer"
fit = json.loads((ROOT / "fit.json").read_text())["source"]
journals = json.loads((ROOT / "panels.json").read_text())
num = {str(q): q for q in range(2, 6)}
num.update(two=2, three=3, four=4, five=5)


def decode(line, j):
    tokens = re.findall(
        r"[a-z0-9]+",
        re.sub(r"\b" + re.escape(j["verb"].lower()) + r"\b", "predicate", line.lower()),
    )
    people = [p.lower() for p in j["people"]]
    places = [p.lower() for p in j["stations"]]
    sites = frozenset(i for i, p in enumerate(places) if p in tokens)
    (qty,) = [num[w] for w in tokens if w in num]
    roles = [tokens.index(p) for p in people]
    cues = {
        "predicate": "VERB",
        **dict.fromkeys(people, "NAME"),
        **dict.fromkeys(places, "SITE"),
        **dict.fromkeys(num, "N"),
    }
    words = ["^", "^"] + [cues.get(w, w) for w in tokens] + ["$", "$"]

    def measure(i):
        a, b, _c, d, e = words[i : i + 5]
        tags = ["prev:" + b, "next:" + d, "left:" + a + " " + b, "right:" + d + " " + e]
        if i == min(roles):
            tags.append("first")
        if i < tokens.index("predicate"):
            tags.append("precedes_predicate")
        return math.fsum(fit["actor"].get(k, 0) for k in tags)

    return (int(measure(roles[0]) < measure(roles[1])), qty, sites)


def render(f, j):
    actor, q, sites = f
    return f"The register says {q} crates were {j['verb']} to {j['people'][1 - actor]} by {j['people'][actor]} at {' or '.join(j['stations'][s] for s in sorted(sites))}."


def blocks(ids):
    if not ids:
        yield ()
        return
    a, *rest = ids
    for length in range(len(rest) + 1):
        for chosen in itertools.combinations(rest, length):
            for tail in blocks([k for k in rest if k not in chosen]):
                yield ((a, *chosen),) + tail


def projections(f):
    def common(ids):
        return frozenset.intersection(*(f[i][2] for i in ids))

    def valid(ids):
        w = fit["group"]
        bits = (
            len({f[i][0] for i in ids}) > 1,
            len({f[i][1] for i in ids}) > 1,
            not common(ids),
        )
        keys = ("different_actor", "different_total", "empty_intersection")
        return w["bias"] + sum(w[name] for name, bit in zip(keys, bits) if bit) >= 0

    ids = range(len(f))
    edges = {e for e in itertools.combinations(ids, 2) if valid(e)}
    cliques = set()
    group = set()
    incid = set()
    for p in blocks(ids):
        if all(e in edges for g in p for e in itertools.combinations(g, 2)):
            cliques.add(p)
        if all(valid(g) for g in p):
            group.add(p)
            for s in common(p[0]):
                incid.add((p, f[0][0], s))
    return edges, cliques, group, incid


# Site assignment prior to any merging. Independent reference.
def reference(f):
    result = set()
    for stations in itertools.product(*(s for a, q, s in f)):
        sigs = [(a, q, s) for (a, q, _), s in zip(f, stations)]
        partitions = {()}
        for i, sig in enumerate(sigs):
            nextset = set()
            for p in partitions:
                nextset.add(p + ((i,),))
                for k, g in enumerate(p):
                    if sigs[g[0]] == sig:
                        nextset.add(p[:k] + (g + (i,),) + p[k + 1 :])
            partitions = nextset
        result.update((p, f[0][0], stations[0]) for p in partitions)
    return result


def run():
    ret = collections.defaultdict(collections.Counter)
    for j in journals:
        if j["split"] == "train":
            continue
        c = ret[j["split"]]
        truth = [(a, q, frozenset(s)) for a, q, s in j["facts"]]
        E, C, G, I = projections(truth)
        assert I == reference(truth)
        c.update(
            rows=1,
            mentions=len(truth),
            edges=len(E),
            cliques=len(C),
            groups=len(G),
            incidences=len(I),
            cliques_excess=len(C - G),
            clique_excess_rows=int(C != G),
        )
        pred = [decode(line, j) for line in j["lines"]]
        assert all(a[1:] == b[1:] for a, b in zip(truth, pred))
        read = [decode(render(f, j), j) for f in pred]
        canonical = [decode(render(f, j), j) for f in truth]
        for name, x in (("input", pred), ("read", read), ("canonical", canonical)):
            e, h, g, l = projections(x)
            metrics = {
                "roles": sum(i[0] == k[0] for i, k in zip(x, truth)),
                "all_roles": x == truth,
                "exact_labeled": l == I,
                "exact_groups": g == G,
                "exact_pairs": e == E,
                "infeasible_from_pairs": len(h - g),
                "pair_excess_rows": h != g,
                "pairwise_exact_groups": h == G,
                "missing_groups": len(G - g),
                "false_groups": len(g - G),
                "missing_edges": len(I - l),
                "false_edges": len(l - I),
                "edges": len(e),
                "groups": len(g),
                "cliques": len(h),
                "labeled": len(l),
            }
            c.update({name + "_" + k: int(v) for k, v in metrics.items()})
        c["read_unchanged"] += int(read == pred)
    return ret


if __name__ == "__main__":
    data = run()
    print("metric", *data)
    for key in next(iter(data.values())):
        print(key, *(x[key] for x in data.values()))
