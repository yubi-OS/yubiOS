"""Q60 blind retrieval compared with an independent occurrence reference."""

import json
from collections import Counter
from functools import cache

import numpy as np
from q59_joint import reference
from q59d_fixture import dumps
from q59d_reader import discover as prior
from q60d_fixture import BUDGETS, POLICIES, ROOT, SCENES, cases, freeze, write
from q60d_reader import discover, replay, verify_proof


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


@cache
def target(facts, north, south):
    label, _, pairs = reference(facts, north, south)
    return label, tuple(pairs)


def read(trial, policy, budget):
    search, archive, reg = trial
    if policy == "self59":
        # Unsafe control only. The search service is its own authority.
        return prior(search, budget=budget)
    if policy == "strict59":
        # Let Q59 discard unknown addresses too. Charge the standard inventory fee.
        eligible = reg["receipts"] if reg else {}
        hits = {a: r for a, r in search["records"].items() if a in eligible}
        return prior(dict(search, records=hits, manifest=reg), budget=budget)
    return discover(search, archive, reg, budget=budget, policy=policy)


def replay_checks(trial, out, stats):
    check(replay(*trial, out), "non-reproducible output")
    stats["replayed"] += 1
    for i, c in enumerate(out["proof"]):
        without = dict(out, proof=out["proof"][:i] + out["proof"][i + 1 :])
        check(not verify_proof(*trial, without), "nonminimal proof")
        proof = list(out["proof"])
        proof[i] = dict(c, text=c["text"] + "!")
        check(not verify_proof(*trial, dict(out, proof=proof)), "citation edit")
        stats["single_deletions_rejected"] += 1
        stats["citation_edits_rejected"] += 1
        stats["archive_citations"] += c["source"] == "archive"


def score(policy, trial, budget, goal, stats, tests):
    a = read(trial, policy, budget)
    check(
        0 <= a["cost"] <= budget and a["cost"] == sum(a["charges"].values()),
        "budget failure",
    )
    stats["credits"] += a["cost"]
    if policy in ("rescue", "subset") and budget == max(BUDGETS):
        for entry in a["trace"]:
            stats["invalid_bodies"] += entry["kind"] == "invalid"
            stats["unavailable_bodies"] += entry["kind"] == "missing"
            stats["archive_reads"] += entry["source"] == "archive"
        for charge, value in a["charges"].items():
            stats["fee_" + charge] += value
    if a["joint"] is None:
        check(a["prediction"] == "defer", "non-atomic delivery")
        stats["defer"] += 1
        stats["discarded_credits"] += a["cost"]
        return 0
    label, joint = goal
    exact = label == a["prediction"] and tuple(map(tuple, a["joint"])) == joint
    stats["exact"] += exact
    stats["wrong_joint"] += not exact
    stats["wrong_verdict"] += label != a["prediction"]
    stats["false_exclusions"] += label in ("supported", "unknown") and a[
        "prediction"
    ] in ("inconsistent", "contradicted")
    if policy != "self59":
        check(exact, "an authenticated decision is unsound")
    if policy == "rescue" and budget == max(BUDGETS):
        replay_checks(trial, a, tests)
    return int(exact)


def report():
    check(
        dumps(freeze()) == dumps(json.loads((ROOT / "design.json").read_text())),
        "design drift",
    )
    by_scenario = {
        s: {
            name: {
                str(b): Counter(
                    exact=0,
                    wrong_joint=0,
                    wrong_verdict=0,
                    false_exclusions=0,
                    defer=0,
                    discarded_credits=0,
                )
                for b in BUDGETS
            }
            for name in POLICIES
        }
        for s in SCENES
    }
    tests = Counter()
    oracle = Counter()
    truth = Counter()
    comparison = {s: [] for s in SCENES}
    for samples, key in cases():
        f = tuple(key["facts"])
        n, s = (int(status == "actual") for status in key["modes"])
        goal = target(f, n, s)
        truth[goal[0]] += 1
        # When a slot disappears, the exact information ceiling is invariance
        # of the joint target across all possible values of the missing slot.
        oracle["north_notice_free"] += goal == target(f, 1 - n, s)
        oracle["first_report_free"] += all(
            goal == target((k, *f[1:]), n, s) for k in range(6)
        )
        for scenario, trial in samples.items():
            table = by_scenario[scenario]
            diff = []
            for b in BUDGETS:
                row = {
                    p: score(p, trial, b, goal, table[p][str(b)], tests)
                    for p in POLICIES
                }
                diff.append(row["rescue"] - row["strict59"])
                if scenario in ("intact", "extra_hit"):
                    check(
                        row["rescue"] == row["strict59"],
                        "behavior drift on valid inputs",
                    )
            comparison[scenario].append(diff)
        # A corrupted directory can make even the checked fallback accept a false record.
        view, archive, _ = samples["forged_rule"]
        forged = discover(view, archive, view["manifest"])
        check(forged["joint"] is not None, "unreplayed replacement")
        tests["registry_replacements"] += 1
        tests["replaced_registry_wrong_joint"] += (
            tuple(map(tuple, forged["joint"])) != goal[1]
        )
        tests["replaced_registry_false_exclusions"] += goal[0] in (
            "supported",
            "unknown",
        ) and forged["prediction"] in ("inconsistent", "contradicted")
    for scene in ("archive_down", "incomplete_register"):
        check(
            by_scenario[scene]["rescue"]["122"]["exact"] == oracle["north_notice_free"],
            "missing-rule bound",
        )
    check(
        by_scenario["miss_report"]["subset"]["122"]["exact"]
        == oracle["first_report_free"],
        "missing-report bound",
    )
    for table in by_scenario.values():
        for policy, metrics in table.items():
            for stats in metrics.values():
                check(
                    stats["exact"] + stats["wrong_joint"] + stats["defer"] == 192,
                    "missing decision",
                )
            if policy in ("rescue", "subset"):
                full = metrics[str(max(BUDGETS))]
                check(
                    sum(v for k, v in full.items() if k.startswith("fee_"))
                    == full["credits"],
                    "fee drift",
                )
    # Sample journals within sizes, pairing policies, never treating versions as independent.
    draws = (
        np.random.default_rng(600573)
        .multinomial(64, np.full(64, 1 / 64), size=(20000, 3))
        .reshape(20000, 192)
    )
    effects = {}
    for s, x in comparison.items():
        delta = np.array(x, dtype=float) * 100
        distr = draws @ delta / 192
        effects[s] = {
            str(b): {
                "difference_pp": float(delta[:, i].mean()),
                "interval95_pp": np.quantile(distr[:, i], [0.025, 0.975]).tolist(),
            }
            for i, b in enumerate(BUDGETS)
        }
    return {
        "units": sum(truth.values()),
        "outcomes": dict(truth),
        "possible": truth["supported"] + truth["unknown"],
        "reference_invariance": dict(oracle),
        "safety_checks": dict(tests),
        "scores": by_scenario,
        "rescue_minus_strict59": effects,
    }


def example():
    data = json.loads((ROOT / "example.json").read_text())
    register = json.loads((ROOT / "example-register.json").read_text())
    return discover(data["search"], data["archive"], register)


if __name__ == "__main__":
    write("results", report())
    write("example-receipt", example())
