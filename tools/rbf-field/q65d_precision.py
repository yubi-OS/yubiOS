"""Exact empirical dyad bootstrap for Q65d. Sensitivity only, never a gate input."""

import argparse
from collections import Counter
from pathlib import Path

from q53_data import load, save

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q65d"


def distribution(deltas):
    """Coefficient counts for independent sampling of whole blocks with replacement."""
    if not deltas:
        raise ValueError("empty block panel")
    weights = Counter(deltas)
    counts = Counter({0: 1})
    for _ in deltas:
        step = Counter()
        for prev, count in counts.items():
            for change, frequency in weights.items():
                step[prev + change] += count * frequency
        counts = step
    if counts.total() != len(deltas) ** len(deltas):
        raise ValueError("incorrect bootstrap mass")
    return counts


def interval(counts):
    """Smallest integer gains reaching 1/40 and 39/40 of the probability mass."""
    acc = 0
    bounds = []
    for x, n in sorted(counts.items()):
        acc += n
        for q in (1, 39):
            if (acc - n) * 40 < q * counts.total() <= acc * 40:
                bounds.append(x)
    return bounds


def summarize(record, size):
    rows = record["registry_counts"]
    if len(rows) != 16 or any(
        n != size or not 0 <= a <= n or not 0 <= b <= n for a, b, n in rows
    ):
        raise ValueError("bad block counts")
    diff = [b - a for a, b, _ in rows]
    if sum(diff) != record["gain"]:
        raise ValueError("gain mismatch")
    n = size * len(rows)
    lower, upper = interval(distribution(diff))
    return {
        "n": n,
        "exact_counts": [lower, upper],
        "seed_lower": record["interval"][0],
        "same_floor_decision": (lower * 50 >= -n) == (record["interval"][0] >= -0.02),
        "block_losses": sum(d < 0 for d in diff),
        "worst": min(diff),
        "best": max(diff),
    }


def panel(pairs):
    report = {}
    for family in ("request", "agenda"):
        tests = pairs[family]
        for arm in ("stock", "q56", "refit", "nine_stock"):
            clean = tests["clean_nine"] if arm == "nine_stock" else tests["clean"][arm]
            report[family + "_" + arm] = {
                "direction": summarize(tests[arm]["direction"], 32),
                "clean": summarize(clean, 16),
            }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    reports = {
        p or "primary": panel(load(ROOT / p / "results.json")["paired"])
        for p in ("", "confirmation", "recovery", "validation")
    }
    if args.output:
        save(args.output, reports)
    elif reports != load(ROOT / "precision.json"):
        raise ValueError("exact interval drift")
    for name, tables in reports.items():
        print(
            name,
            [
                (a, k)
                for a, row in tables.items()
                for k, v in row.items()
                if not v["same_floor_decision"]
            ],
        )
