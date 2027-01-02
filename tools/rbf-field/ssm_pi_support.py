"""pi_phi.md on historical joint supports and weighted event partitions."""

import itertools
import json
import math
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

import numpy as np
import ssm_catalogue as catalogue
import ssm_graph_recurrence as graph
import ssm_incidence as inc
from ssm_information import information, kl

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/constants/transfer"


def entropy(p):
    return -math.fsum(float(x) * math.log2(x) for x in p.ravel() if x > 0)


@lru_cache(maxsize=1024)
def measure(codes):
    """Equal weight per admitted labeled cell. Empty support has no probability law."""
    if any(c not in range(4) for c in codes):
        raise ValueError("expected two-column truth masks")
    a = inc.matrix(codes)
    if not a.any():
        return None
    p = a / a.sum()
    q = np.outer(p.sum(1), p.sum(0))
    added = (a == 0) & (q > 0)
    h, hq = entropy(p), entropy(q)
    mi = information(a)
    d = kl(p.ravel(), q.ravel())
    if max(abs(hq - h - mi), abs(mi - d), information(q)) > 1e-11:
        raise ArithmeticError("inconsistent independence cost")
    return {
        "joint_bits": h,
        "product_bits": hq,
        "kl_bits": d,
        "mi_bits": mi,
        "invalid_mass": float(q[added].sum()),
        "added_cells": int(added.sum()),
    }


def summary(counts):
    """One equal weight per source case, including repetitions, never per matrix."""
    nonempty = [(n, v) for c, n in counts.items() if (v := measure(c)) is not None]
    n = sum(w for w, _ in nonempty)
    affected = [(w, v) for w, v in nonempty if v["added_cells"]]

    def means(rows):
        total = sum(w for w, _ in rows)
        if not total:
            return None
        return {
            k: math.fsum(w * v[k] for w, v in rows) / total
            for k in (
                "joint_bits",
                "product_bits",
                "kl_bits",
                "mi_bits",
                "invalid_mass",
            )
        }

    return {
        "cases": counts.total(),
        "undefined_empty": counts.total() - n,
        "defined": n,
        "affected": sum(w for w, _ in affected),
        "added_cells": sum(w * v["added_cells"] for w, v in affected),
        "mean_defined": means(nonempty),
        "mean_affected": means(affected),
    }


def historical():
    original = json.loads((ROOT / "catalogue.json").read_text())
    groups = catalogue.streams()
    if groups.keys() != original["catalogue"].keys():
        raise ValueError("changed sources")
    families = {"q58": Counter(), "q59": Counter()}
    by_stream = {}
    for name, rows in groups.items():
        counts = Counter()
        digest = sha256()
        for ident, labels, codes in rows:
            digest.update(
                json.dumps((ident, labels, codes), separators=(",", ":")).encode()
                + b"\n"
            )
            counts[codes] += 1
        frozen = original["catalogue"][name]
        stats = summary(counts)
        if (
            digest.hexdigest() != frozen["ordered_table_sha256"]
            or stats["cases"] != frozen["counts"]["tables"]
            or stats["undefined_empty"] != frozen["counts"]["all_zero"]
        ):
            raise ValueError(f"changed {name} archive")
        by_stream[name] = stats
        family = "q59" if name in {"pilot", "journal", "extended"} else "q58"
        families[family].update(counts)
    total = families["q58"] + families["q59"]
    if len(total) != original["distinct_supports"] or total.total() != 36328:
        raise ValueError("historical support count")
    return {
        "sources": by_stream,
        "families": {k: summary(v) for k, v in families.items()},
        "all": summary(total),
    }


def weighted_cycle():
    """The chordless cycle has only singleton and edge blocks. Enumerate matchings."""
    archive = json.loads((ROOT / "graphs.json").read_text())["controls"][
        "weighted_cycle"
    ]
    edges = {(i, j): w for i, j, w in archive["edges"]}
    if set(edges) != {(i, i + 1) for i in range(8)} | {(0, 8)}:
        raise ValueError("expected the nine-vertex cycle")
    matched = []
    for flags in itertools.product((0, 1), repeat=len(edges)):
        nodes = [v for e, b in zip(edges, flags, strict=True) if b for v in e]
        if len(set(nodes)) == len(nodes):
            matched.append(flags)
    mask = np.array(matched)
    rewards = np.array(list(edges.values()))
    scores = mask @ rewards
    nbest = int((scores == scores.max()).sum())
    if len(scores) != archive["count"] or scores.max() != archive["best"]:
        raise ValueError("changed demo graph")
    error = 0.0
    rows = []
    for beta in (0, 1, 2, 4, 8):
        solved = graph.solve(9, edges, beta)
        if (
            solved["count"] != len(scores)
            or solved["best"] != scores.max()
            or solved["labels"] != archive["labels"]
        ):
            raise ValueError("changed graph support or optimum")
        marginal = np.array([solved["join"][i][j] for i, j in edges])
        expected = float(marginal @ rewards)
        bits = (solved["log_Z"] - beta * expected) / math.log(2)
        w = np.exp(beta * (scores - scores.max()))
        p = w / w.sum()
        deficit = kl(p, np.full_like(p, 1 / len(p)))
        error = max(
            error,
            abs(bits - entropy(p)),
            abs(bits + deficit - math.log2(len(p))),
            abs(expected - p @ scores),
            float(max(abs(marginal - p @ mask))),
        )
        rows.append(
            {
                "beta": beta,
                "entropy_bits": bits,
                "effective_partitions": 2**bits,
                "kl_uniform_bits": deficit,
                "expected_reward": expected,
                "optimal_mass": float(p[scores == scores.max()].sum()),
            }
        )
    if error > 1e-11:
        raise ArithmeticError("weighted entropy mismatch")
    return {
        "count": len(scores),
        "optimal_count": nbest,
        "best": int(scores.max()),
        "limit_bits": math.log2(nbest),
        "max_abs_error": float(error),
        "sweep": rows,
    }


def run():
    return {"historical": historical(), "weighted_cycle": weighted_cycle()}
