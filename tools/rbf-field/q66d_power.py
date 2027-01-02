"""Joint planning sensitivity only. No human labels or promotion decisions."""

import argparse
import math
from pathlib import Path

import numpy as np
from q53_data import load, save
from q66_holdout import (
    ENDPOINTS,
    ROOT,
    planned_tail,
    preservation,
    require,
    zero_error_size,
)

DEST = ROOT / "q66d" / "power.json"
LOOKS = (1, 2)
GROUPS = (ENDPOINTS[:4], ENDPOINTS[4:5], ENDPOINTS[5:])
TAIL = planned_tail(1, len(LOOKS))
DRAWS = 20000
RANK = math.ceil(DRAWS * TAIL)
GUARD = math.ceil(DRAWS * TAIL / 4)
SEED = 6625201
SAFETY = zero_error_size(0.01, TAIL)
REVISIONS = (
    "Q51",
    "Q51b",
    "Q52",
    "Q53",
    "Q54",
    "Q54 feedback",
    "Q55",
    "Q55b",
    "Q56",
    "Q56 validation",
    "Q57",
    "Q58",
    "Q58 validation",
    "Q59 pilot",
    "Q59",
    "Q60",
    "Q60 mixed",
    "Q60 validation",
    "Q61",
    "Q61 retrain",
    "Q62",
    "Q62b",
    "Q63",
    "Q64",
    "Q64b",
    "Q65",
    "Q65b",
    "Q65c",
    "Q65d",
    "Q65d recovery",
    "Q65e",
    "Q66",
    "Q66b",
    "Q66c pilot",
    "Q66c trial",
    "Q66d",
)
COSTS = [1, 2, 4, 8, 16, 32, 64, 128]
CASES = [
    ("null", 64, 100, 100, 0.0, 2048),
    ("half", 64, 50, 50, 0.05, 1024),
    ("initial", 64, 100, 100, 0.05, 1024),
    ("paired_documents", 64, 100, 50, 0.05, 1024),
    ("larger_effect", 64, 100, 100, 0.10, 1024),
    ("expanded", 512, 512, 512, 0.10, 512),
    ("expanded_small_effect", 1600, 1600, 1600, 0.05, 512),
    ("null_guard_check", 64, 100, 100, 0.0, 4096),
]


def plan():
    return {
        "status": "blocked before scoring",
        "exploratory": list(REVISIONS),
        "candidate": "29-position eight-cost risk screen + cautious span and absence envelope",
        "cost_grid": COSTS,
        "comparators": ["Q65e", "development winner by endpoint"],
        "gates": [
            "16 Q65e lower bounds",
            "vector",
            "source",
            "warrants",
            "delivery",
            "safety",
            "nonempty",
            "explicit empty",
        ],
        "groups": [list(g) for g in GROUPS],
        "looks": [
            {
                "index": i,
                "split": split,
                "seed": SEED + i,
                "status": "unopened",
                "candidate_sha256": None,
                "control_sha256": None,
                "input_sha256": None,
                "cost_receipt_sha256": None,
                "contrasts": 12,
                "tail": planned_tail(i, len(LOOKS)),
            }
            for i, split in zip(LOOKS, ("test", "replication"), strict=True)
        ],
        "draws": DRAWS,
        "order_statistic": RANK,
        "guard_order_statistic": GUARD,
        "guard_tail": TAIL / 4,
        "initial_counts_per_look": {
            "controlled_clusters": 64,
            "prose_a_docs": 100,
            "prose_b_docs": 100,
            "min_prose_clusters_each": 30,
        },
        "cost_rule": "harm upper <= 0.2 at 0.05/8 and positive net. Highest net then highest cost. Fallback Q65e.",
        "stop": "One revision. Any failed prerequisite or contrast stops the sequence. No recycling.",
        "development_power_sha256": None,
        "eligibility_sha256": None,
        "preservation_sha256": None,
        "safety_families_per_look": SAFETY,
        "zero_upper": 1 - TAIL ** (1 / SAFETY),
        "target_power": 0.80,
        "minimum_gain": 0.05,
        "conditional_on_preservation": True,
    }


def counts(mask):
    """Wilson interval for Monte Carlo variation conditional on frozen bootstrap draws."""
    n = len(mask)
    k = int(np.count_nonzero(mask))
    p = k / n
    z = 1.95996398454
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    r = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / d
    return {
        "success": k,
        "n": n,
        "rate": p,
        "mc95": [0.0 if k == 0 else c - r, 1.0 if k == n else c + r],
    }


def outcomes(rng, n, reps, dim, gain):
    """One binary result per arm and whole group. All repeats in a group move together."""
    # Shared draw across endpoints in 1/2 of groups and across arms 3/4 of the time.
    # Otherwise endpoints or arms have independent random draws.
    shared = rng.random((n, reps, 1, 1))
    common = np.where(
        rng.random((n, reps, 1, 1)) < 0.5, shared, rng.random((n, reps, dim, 1))
    )
    x = np.where(
        rng.random((n, reps, dim, 1)) < 0.75, common, rng.random((n, reps, dim, 3))
    )
    p = [0.72 + gain, 0.70 if gain else 0.72, 0.72]
    wins = (x < p).astype(np.int8)
    return wins[..., :1] - wins[..., 1:]


def nonpositive_draws(rng, deltas):
    """Same whole-cluster resamples as paired_bounds. Common positive denominators only."""
    n, reps, d, c = deltas.shape
    require(
        n >= 2 and c == 2 and np.isin(deltas, (-1, 0, 1)).all(), "invalid cluster gains"
    )
    require(n < 2**24, "integer precision")
    # Float32 products and sums of integer multiplicities are exact under this limit.
    # For a fixed cluster order and seed, the same draws apply to every simulated study.
    data = deltas.reshape(n, -1).astype(np.float32)
    nonpositive = np.zeros(data.shape[1], dtype=int)
    for _ in range(DRAWS // 500):
        w = rng.multinomial(n, np.full(n, 1 / n), size=500).astype(np.float32)
        nonpositive += np.count_nonzero(w @ data <= 0, axis=0)
    return nonpositive.reshape(reps, d, c)


def simulate(index, scenario, controlled, docs, authors, gain, reps):
    require(
        docs >= authors >= 30 and docs % authors == 0 and controlled >= 64, "panel size"
    )
    require(0 <= gain <= 0.28 and reps > 0, "invalid assumptions")
    rng = np.random.default_rng(SEED + 100 + index)
    results = []
    for i in LOOKS:
        boot = np.random.default_rng(SEED + i)
        tests = []
        for group, n in zip(GROUPS, (controlled, authors, authors), strict=True):
            delta = outcomes(rng, n, reps, len(group), gain)
            tests.append(nonpositive_draws(boot, delta))
        results.append(np.concatenate(tests, axis=1))
    outcomes_by_rank = np.stack(results, axis=1)
    # The archived candidate-specific replay is deterministic and shared by both looks.
    # A 10% common gate failure is a stress assumption, not a fitted probability.
    common = rng.random(reps) >= 0.1
    safety = rng.random((reps, len(LOOKS)))
    return {
        "case": scenario,
        "controlled_clusters_per_look": controlled,
        "docs_per_collection_per_look": docs,
        "clusters_per_collection_per_look": authors,
        "gain": gain,
        "simulation_seed": SEED + 100 + index,
        "nominal": summarize(outcomes_by_rank < RANK, common, safety),
        "guard": summarize(outcomes_by_rank < GUARD, common, safety),
    }


def summarize(tests, common, safety):
    passed = tests.all(axis=(2, 3))
    both = passed.all(axis=1)
    stress = {}
    for risk in (0.0, 0.0001, 0.001):
        survives = (safety < (1 - risk) ** SAFETY).all(axis=1)
        stress[str(risk)] = {
            "conditional": counts(both & survives),
            "with_shared_regression_risk": counts(both & survives & common),
            "ceiling_if_all_contrasts_pass": (1 - risk) ** (SAFETY * len(LOOKS)),
        }
    return {
        "per_look_by_endpoint_and_control": tests.sum(axis=0).tolist(),
        "each_look": list(map(counts, passed.T)),
        "prose_both_looks": counts(tests[:, :, 4:, :].all(axis=(1, 2, 3))),
        "controlled_both_looks": counts(tests[:, :, :4, :].all(axis=(1, 2, 3))),
        "any_positive_contrast": counts(tests.any(axis=(1, 2, 3))),
        "joint_at_family_failure_probability": stress,
    }


def study():
    historical = preservation()
    require(len(historical) == 16, "preservation incomplete")
    base = ROOT / "q65e"
    return {
        "ledger": plan(),
        "historical_intervals": historical,
        "historical_gates": load(base / "gates.json"),
        "sensitivity": [simulate(i, *case) for i, case in enumerate(CASES)],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path)
    args = parser.parse_args()
    result = study()
    if args.write:
        save(args.write, result)
    elif result != load(DEST):
        raise ValueError("power replay drift")
    for case in result["sensitivity"]:
        print(
            case["case"],
            case["guard"]["joint_at_family_failure_probability"]["0.0"]["conditional"],
        )
