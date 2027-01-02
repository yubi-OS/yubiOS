"""Nexus diagnostic. Score frozen role decisions without training or re-ranking.

Run python tools/rbf-field/nexus_agreement.py rows.json agreement.json
Only jointly available role bits are compared. Each panel is scored separately.
"""

import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import quantiles

TRIPLES = {
    "base": ("first", "cosine", "hard"),
    "matched": ("pair", "cosine", "hard"),
    "without_voice": ("first", "novoice", "hard"),
}
BITS = ("first", "cosine", "hard", "pair", "novoice", "q56")
DRAWS = 10000
SEED = 5607


def tally(row, readers):
    """Decision and unanimity use only the three specified predictions."""
    yes = sum(row[key] for key in readers)
    return int(yes >= 2), yes in (0, 3)


def gap_weights(gaps, budget):
    """Probability of review under uniform tie-breaking at the gap cutoff."""
    if budget == 0:
        return [0.0] * len(gaps)
    cutoff = sorted(gaps)[budget - 1]
    left = budget - sum(x < cutoff for x in gaps)
    fraction = left / gaps.count(cutoff)
    return [fraction if x == cutoff else float(x < cutoff) for x in gaps]


def scatter(blocks):
    """Sum within-cell centered squares for the sum and the individual errors.

    In a fixed truth cell each signed residual is either 0 or the same sign,
    so miss counts suffice. The sum of squared miss counts *per observation*
    preserves all cross terms. Pool scatter, not per-cell variance ratios.
    """
    cells = defaultdict(lambda: [0, 0, 0, 0, 0])
    for block in blocks:
        for key, a, b, c in block:
            stat = cells[key]
            stat[0] += 1
            stat[1] += a
            stat[2] += b
            stat[3] += c
            stat[4] += (a + b + c) ** 2
    full, diagonal, null = [], [], []
    for n, a, b, c, squared in cells.values():
        full.append((n * squared - (a + b + c) ** 2) / n)
        diagonal.append(sum(m * (n - m) for m in (a, b, c)) / n)
        null.append(a * b * c / (n * n))
    return math.fsum(full), math.fsum(diagonal), math.fsum(null)


def dependence(rows, readers, draws=0):
    clusters = defaultdict(list)
    for row in rows:
        cell = row["truth"], row["order"], row["voice"]
        errors = tuple(int(row[key] != row["truth"]) for key in readers)
        clusters[row["group"]].append((cell, *errors))
    blocks = [clusters[g] for g in sorted(clusters)]
    full, diag, expected = scatter(blocks)
    out = {
        "within_variance_of_mean": full / (9 * len(rows)),
        "without_cross_covariance": diag / (9 * len(rows)),
        "variance_ratio": full / diag if diag else None,
        "independence_expected_all_wrong": expected,
    }
    if draws:
        rng = random.Random(SEED)
        ratios = []
        for _ in range(draws):
            a, b, _ = scatter(rng.choices(blocks, k=len(blocks)))
            if b:
                ratios.append(a / b)
        out["valid_resamples"] = len(ratios)
        out["ratio_interval_95"] = None
        if len(ratios) >= 2:
            q = quantiles(ratios, n=40, method="inclusive")
            out["ratio_interval_95"] = [q[0], q[-1]]
    return out


def compare(rows, decisions):
    repairs = harms = correct = 0
    for row, bit in zip(rows, decisions, strict=True):
        hit = bit == row["truth"]
        q56_hit = row["q56"] == row["truth"]
        correct += hit
        repairs += hit and not q56_hit
        harms += q56_hit and not hit
    return {"correct": correct, "repairs_vs_q56": repairs, "harms_vs_q56": harms}


def score_triple(rows, readers, draws=0):
    decisions, unanimous = zip(*(tally(r, readers) for r in rows))
    misses = [r["q56"] != r["truth"] for r in rows]
    reviews = len(rows) - sum(unanimous)
    weights = gap_weights([r["gap"] for r in rows], reviews)
    blind = sum(a and b for a, b in zip(misses, unanimous))
    patterns = Counter(
        "".join(str(int(r[k] != r["truth"])) for k in readers) for r in rows
    )
    return {
        "readers": list(readers),
        "miss_patterns": dict(patterns),
        "unanimous": sum(unanimous),
        "all_wrong": patterns["111"],
        "majority": compare(rows, decisions),
        "review": {
            "budget": reviews,
            "q56_errors_in_disagreements": sum(misses) - blind,
            "q56_errors_in_unanimity": blind,
            "q56_errors_at_equal_budget_low_gap": math.fsum(
                w for w, miss in zip(weights, misses) if miss
            ),
            "q56_errors_at_equal_budget_random": reviews * sum(misses) / len(rows),
        },
        **dependence(rows, readers, draws),
    }


def noise(rows, probability):
    """Exact expectations when one uniformly drawn base vote may be reversed.

    A flip on a unanimous row always creates disagreement and leaves majority
    unchanged. On a split it creates agreement with probability 1/3 and
    reverses the majority with probability 2/3. Q56 is never perturbed.
    """
    equal, wrong, correct, flagged = [], [], [], []
    for row in rows:
        bit, unanimous = tally(row, TRIPLES["base"])
        p_equal = 1 - probability if unanimous else probability / 3
        p_switch = 0 if unanimous else probability * 2 / 3
        hit = bit == row["truth"]
        equal.append(p_equal)
        wrong.append(0 if hit else p_equal)
        correct.append(1 - p_switch if hit else p_switch)
        if row["q56"] != row["truth"]:
            flagged.append(1 - p_equal)
    return {
        "flip_probability": probability,
        "expected_unanimous": math.fsum(equal),
        "expected_all_wrong": math.fsum(wrong),
        "expected_majority_correct": math.fsum(correct),
        "expected_q56_errors_in_disagreements": math.fsum(flagged),
    }


def panel(inputs):
    rows = [r for r in inputs if r.get("valid", True)]
    result = {
        "total": len(inputs),
        "eligible": len(rows),
        "eligible_pairs": len({r["group"] for r in rows}),
        "excluded_ids": sorted(r["id"] for r in inputs if not r.get("valid", True)),
    }
    if not rows:
        return result
    for r in rows:
        if any(r[k] not in (0, 1) for k in (*BITS, "truth")):
            raise ValueError("An eligible record needs a binary label and all six bits")
        if not math.isfinite(r["gap"]) or r["gap"] < 0:
            raise ValueError("Expected a finite absolute Q56 score gap")
    result["reader_scores"] = {k: compare(rows, [r[k] for r in rows]) for k in BITS}
    result["triples"] = {
        tag: score_triple(rows, names, DRAWS if tag == "base" else 0)
        for tag, names in TRIPLES.items()
    }
    # Give first and cosine one joint vote when they agree, none otherwise.
    # The signed reader resolves ties, so this control equals hard exactly.
    result["one_vote_per_family"] = result["reader_scores"]["hard"]
    result["negative_control"] = [noise(rows, p) for p in (0.25, 0.5, 1.0)]
    return result


def report(rows):
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Repeated observation ID")
    if {r["panel"] for r in rows} != {"primary", "factor"}:
        raise ValueError("Expected both the prose and factorial panels")
    return {
        "draws": DRAWS,
        "seed": SEED,
        "unit": "unordered name pair",
        "within": ["truth", "order", "voice"],
        **{
            p: panel([r for r in rows if r["panel"] == p])
            for p in ("primary", "factor")
        },
    }


if __name__ == "__main__":
    source, target = map(Path, sys.argv[1:])
    results = report(json.loads(source.read_text(encoding="utf-8")))
    target.write_text(
        json.dumps(results, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
