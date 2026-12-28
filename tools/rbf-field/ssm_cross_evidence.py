"""Exact event support and conditional soft vs. hard evidence on registered journals."""

import itertools
from functools import cache
from types import SimpleNamespace

import numpy as np
from ssm_cross_challenge import oracle
from ssm_cross_language import infer
from ssm_cross_panel import read_fields, receipt
from ssm_graph_recurrence import solve, support


def strip(row):
    return {k: row[k] for k in ("people", "stations", "verb", "lines")}


@cache
def grid(n):
    """Each state specifies a partition, its block senders and the focal block's site."""
    if not 1 <= n <= 6:
        raise ValueError("expected one to six reports")
    pairs = list(itertools.combinations(range(n), 2))
    parts = support(n, dict.fromkeys(pairs, 0.0))
    blocks = []
    assigns = []
    index = []
    sites = []
    prior = []
    for i, part in enumerate(parts):
        size = 1 + max(part)
        blocks.append(
            [sum(1 << j for j, x in enumerate(part) if x == b) for b in range(size)]
        )
        for senders, site in itertools.product(
            itertools.product(range(2), repeat=size), range(4)
        ):
            assigns.append([senders[b] for b in part])
            index.append(i)
            sites.append(site)
            prior.append(-size * np.log(2) - np.log(4 * len(parts)))
    actor = np.array(assigns)
    ix = np.array(index)
    code = 8 * ix + 4 * actor[:, 0] + np.array(sites)
    return SimpleNamespace(
        parts=parts,
        pairs=pairs,
        blocks=blocks,
        actor=actor,
        index=ix,
        site=np.array(sites),
        code=code,
        prior=np.array(prior),
    )


def incidence(g, weights):
    return np.bincount(g.code, weights=weights, minlength=8 * len(g.parts)).reshape(
        -1, 8
    )


def costs(g, denied, locations, actors=None):
    bad = np.array([sum(denied.get(m, False) for m in group) for group in g.blocks])
    common = np.array(
        [
            [
                all(site in loc for j, loc in enumerate(locations) if p[j] == 0)
                for site in range(4)
            ]
            for p in g.parts
        ]
    )
    loss = bad[g.index] + (~common[g.index, g.site]).astype(int)
    if actors is not None:
        loss += (g.actor != actors).sum(1)
    return loss


def learned(row, model):
    """The registered observation interface, separate from any labeled reference."""
    row = strip(row)
    g = grid(len(row["lines"]))
    if (
        len(row["people"]) != 2
        or len(row["stations"]) != 4
        or len(set(row["people"] + row["stations"])) != 6
    ):
        raise ValueError("expected two participants and four distinct stations")
    out = infer(row, model)
    denied = {k: v < 0 for k, v in out["groups"].items()}
    loc = [read_fields(row, t)[1] for t in row["lines"]]
    group = costs(g, denied, loc)
    loss = group + (g.actor != out["actor"]).sum(1)
    edges = {
        (i, j): out["groups"][(1 << i) | (1 << j)]
        for i, j in g.pairs
        if not denied[(1 << i) | (1 << j)]
    }
    return SimpleNamespace(
        g=g,
        loss=loss,
        group=group,
        edges=edges,
        matrix=incidence(g, loss == 0) > 0,
        **out,
    )


def reference(facts):
    """Evaluation-only constraints. Cross-check every feasible partition separately."""
    g = grid(len(facts))
    denied = {}
    for k in range(1, 1 << len(facts)):
        f = [t for i, t in enumerate(facts) if (k >> i) & 1]
        denied[k] = len({(y, q) for y, q, _ in f}) != 1 or not set.intersection(
            *(set(t[2]) for t in f)
        )
    loss = costs(g, denied, [t[2] for t in facts], [t[0] for t in facts])
    matrix = incidence(g, loss == 0) > 0
    feasible = [p for p, x in zip(g.parts, matrix.any(1), strict=True) if x]
    if feasible != oracle(facts):
        raise ValueError("reference partition disagreement")
    return loss, matrix, denied


def emitted(row, slots):
    return dict(
        strip(row),
        lines=[
            receipt(row, t, int(y)) for t, y in zip(row["lines"], slots, strict=True)
        ],
    )


def describe(row, model):
    src = learned(row, model)
    return {
        "verified": False,
        "actor": src.actor,
        "margin": src.margin,
        "receipt": emitted(row, src.actor)["lines"],
        "pair_graph": solve(len(src.actor), src.edges),
        "possible": [
            {
                "grouping": p,
                "focal": [(int(k) // 4, int(k) % 4) for k in np.flatnonzero(m)],
            }
            for p, m in zip(src.g.parts, src.matrix, strict=True)
            if m.any()
        ],
    }


def posterior(g, margin, loss, penalty):
    """Log-space normalization. Support is defined independently of roundoff."""
    if not np.isfinite(margin).all() or (
        penalty != "hard" and (not np.isfinite(penalty) or penalty < 0)
    ):
        raise ValueError("finite logits and nonnegative penalty required")
    raw = g.prior + 0.5 * ((1 - 2 * g.actor) @ margin)
    if penalty == "hard":
        if np.min(loss) > 0:
            raise ValueError("empty permitted support")
        raw[loss > 0] = -np.inf
    else:
        raw -= penalty * loss
    w = np.exp(raw - raw.max())
    w /= w.sum()
    return w @ (1 - 2 * g.actor), w


def topology(gold, proposed):
    """Compare fixed rows and columns. Count conditional changes on reference rows."""
    a, b = gold.any(1), proposed.any(1)
    sa, sb = (
        np.linalg.svd(m.astype(float), compute_uv=False) for m in [gold, proposed]
    )
    same = np.max(abs(sa - sb)) < 1e-9
    diff = (gold != proposed).any(1)
    return {
        "exact": int(not diff.any()),
        "spectrum": int(same),
        "collision": int(same and diff.any()),
        "partitions": int(np.array_equal(a, b)),
        "wrong_conditional": int((diff & a).sum()),
        "lost": int((gold & ~proposed).sum()),
        "extra": int((proposed & ~gold).sum()),
        "missing_rows": int((a & ~b).sum()),
        "extra_rows": int((b & ~a).sum()),
        "phi": int(abs(sa[0] - (1 + np.sqrt(5)) / 2) < 1e-9),
        "contains_phi": int(np.any(abs(sa - (1 + np.sqrt(5)) / 2) < 1e-9)),
        "rank1": int(np.count_nonzero(sa > 1e-9) == 1),
        "rows": int(a.sum()),
        "links": int(gold.sum()),
    }


def graph_scores(src, truth, denied):
    g = src.g
    n = len(src.actor)
    pair = solve(n, src.edges)
    possible = set(support(n, src.edges))
    if len(possible) != pair["count"]:
        raise ValueError("graph counter")
    ref = {g.parts[i] for i in np.flatnonzero(truth.any(1))}
    whole = {g.parts[i] for i in np.flatnonzero(src.matrix.any(1))}
    # Isolate insufficiency of pairwise information even with correct dyads.
    exact = {(i, j): 1 for i, j in g.pairs if not denied[(1 << i) | (1 << j)]}
    ideal = set(support(n, exact))
    return {
        "pair_exact": int(possible == ref),
        "pair_added": len(possible - ref),
        "pair_lost": len(ref - possible),
        "best_permitted": int(tuple(pair["labels"]) in ref),
        "whole_exact": int(whole == ref),
        "ideal_pair_exact": int(ideal == ref),
        "ideal_pair_added": len(ideal - ref),
        "subsets": len(src.groups),
        "bad_subsets": sum((s < 0) != denied[k] for k, s in src.groups.items()),
    }
