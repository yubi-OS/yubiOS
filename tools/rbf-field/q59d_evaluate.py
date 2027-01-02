"""Score the paid reader without exposing the fixture labels to acquisition."""

import itertools
import json
from collections import Counter
from copy import deepcopy

import numpy as np
from q59_joint import reference
from q59d_fixture import ROOT, build, cases, digest, dumps, make, write
from q59d_reader import (
    BUDGETS,
    POLICIES,
    complete,
    discover,
    lookup,
    posterior,
    proof_for,
    replay,
    verify_proof,
)


def truth(key):
    row = tuple(key["facts"]) + tuple(int(x == "actual") for x in key["modes"])
    label, _, joint = reference(row[:-2], *row[-2:])
    return row, label, [list(x) for x in joint]


def attack(bundle, ans, key):
    """One failure per intervention. Costs of offline audits are separate."""
    counts = Counter()
    assert replay(bundle, ans) and verify_proof(bundle, ans)
    for addr in ans["proof"]:
        trimmed = dict(ans, proof=[s for s in ans["proof"] if s != addr])
        assert not verify_proof(bundle, trimmed)
        counts["proof_removed"] += 1
    for site in (1, 2):
        p = next(x for x, k in key["topics"].items() if k == site)
        altered = deepcopy(bundle)
        del altered["records"][p]
        a = discover(altered)
        assert a["reason"] == "inventory mismatch" and a["cost"] == 2
        counts["unlisted_omission"] += 1
        # What if the inventory itself lies? Turn an actual limit into a quote,
        # including a matching replacement receipt. No independent truth source.
        if key["modes"][site - 1] == "actual":
            bad = deepcopy(bundle)
            body = bad["records"][p]["body"]
            body["text"] = '"' + body["text"] + '"'
            bad["manifest"]["receipts"][p] = digest(dumps(body))
            substituted = discover(bad)
            counts["substituted_authority"] += 1
            counts["joint_changed_with_bad_authority"] += (
                substituted["joint"] != ans["joint"]
            )
            counts["claim_changed_with_bad_authority"] += (
                substituted["prediction"] != ans["prediction"]
            )
    counts["absent_manifest"] += 1
    assert discover(dict(bundle, manifest=None))["prediction"] == "defer"
    for cite in ans["citations"]:
        addr = cite["address"]
        bad = deepcopy(bundle)
        item = bad["records"][addr]
        old = item.pop("body")
        miss = discover(bad)
        assert miss["reason"] == "fetch failed"
        counts["read_failures"] += 1
        counts["failed_total_cost"] += miss["cost"]
        # Replace this requested source by a well-formed but different statement.
        item["body"] = dict(old, text=bundle["query"])
        if item["body"] == old:
            item["body"]["text"] = '"' + bundle["query"] + '"'
        forged = discover(bad)
        assert (
            forged["reason"] == "invalid receipt" and forged["cost"] == miss["cost"] + 3
        )
        assert not replay(bad, ans)
        counts["forged_" + ("facts" if cite["kind"] == "report" else "notices")] += 1
        counts["forged_total_cost"] += forged["cost"]
    return counts


def benchmark(bundles, policy):
    costs = []
    allproofs = []
    truth_counts = Counter()
    full_costs = Counter()
    checks = Counter()
    bybudget = {str(b): Counter() for b in BUDGETS}
    for bundle, key in bundles:
        _, label, joint = truth(key)
        answer = discover(bundle, policy=policy)
        assert answer["joint"] == joint and answer["prediction"] == label
        assert replay(bundle, answer) and verify_proof(bundle, answer)
        costs.append(answer["cost"])
        full_costs.update(answer["charges"])
        truth_counts[label] += 1
        allproofs.append(len(answer["proof"]))
        if policy == "value":
            checks.update(attack(bundle, answer, key))
        for budget in BUDGETS:
            a = discover(bundle, policy=policy, budget=budget)
            assert a["cost"] <= budget
            out = bybudget[str(budget)]
            val = a["prediction"]
            out["credits"] += a["cost"]
            if val == "defer":
                out["defer"] += 1
                out["deferred_credits"] += a["cost"]
                assert a["joint"] is None and a["cost"] <= budget < answer["cost"]
                continue
            out["delivered"] += 1
            out[val] += 1
            out["false_exclusions"] += int(
                label in ("supported", "unknown")
                and val in ("inconsistent", "contradicted")
            )
            out["wrong"] += int(val != label or a["joint"] != joint)
            assert not out["wrong"] and not out["false_exclusions"]
    return (
        {
            "joint_targets": dict(truth_counts),
            "mean_cost": sum(costs) / len(costs),
            "charges": dict(full_costs),
            "proof_sizes": dict(Counter(allproofs)),
            "by_budget": bybudget,
            "mean_by_reports": {
                str(n): float(v.mean())
                for n, v in enumerate(np.array(costs).reshape(3, -1), 2)
            },
        },
        np.array(costs),
        checks,
    )


def compare(value, base, draws):
    def estimate(x):
        s = x.reshape(3, -1)[np.arange(3)[None, :, None], draws].mean((1, 2))
        return {
            "mean": float(x.mean()),
            "interval": np.quantile(s, [0.025, 0.975]).tolist(),
        }

    out = {
        "credits_saved": estimate(base - value),
        "cheaper": int((value < base).sum()),
        "costlier": int((value > base).sum()),
    }
    out["more_at_budget"] = {
        str(b): estimate((value <= b).astype(int) - (base <= b).astype(int))
        for b in BUDGETS
    }
    return out


def optimum(bundles):
    minimum = [len(proof_for(truth(k)[0])) for _, k in bundles]
    pilot = lookup((None,) * 5, 3)[1]
    earlier = json.loads((ROOT.parent.parent / "information.json").read_text())[
        "locator"
    ]["mean"]
    assert abs(pilot - earlier) < 1e-10
    return {
        "min_body_counts": dict(Counter(minimum)),
        "mean_hindsight_credits": 2 + 10 * sum(minimum) / len(minimum),
        "hindsight_ceiling": {
            str(b): sum(2 + 10 * c <= b for c in minimum) for b in BUDGETS
        },
        "pilot_perfect_positions": pilot,
        "perfect_semantic_slot_reads": {
            str(n): lookup((None,) * (n + 2))[1] for n in (2, 3, 4)
        },
    }


def verification_domain():
    count = 0
    for n in (2, 3, 4):
        for f in itertools.product(range(6), repeat=n):
            for a, b in itertools.product(range(2), repeat=2):
                if complete(f, (a, b)) != reference(f, a, b)[2]:
                    raise ArithmeticError((f, a, b))
                count += 1
    return count


def report():
    if not __debug__:
        raise ValueError("assertion checks must be enabled")
    for name, data in build().items():
        if dumps(data) != dumps(json.loads((ROOT / (name + ".json")).read_text())):
            raise ValueError("fixture changed " + name)
    bundles = list(cases())
    table = {}
    costs = {}
    attacks = Counter()
    for policy in POLICIES:
        table[policy], costs[policy], checks = benchmark(bundles, policy)
        attacks.update(checks)
    assert np.array_equal(costs["fixed"], costs["value_no_titles"])
    # Category accuracy at the first decision. No access to other titles or bodies.
    confusion = np.zeros((4, 4), dtype=int)
    content = Counter()
    for bundle, key in bundles:
        content.update(key["modes"])
        for addr, k in key["topics"].items():
            p = posterior(
                bundle["records"][addr]["title"], (len(key["facts"]), 1, 1, 3)
            )
            confusion[k, int(np.argmax(p))] += 1
    draws = np.random.default_rng(590503).integers(128, size=(20000, 3, 128))
    return {
        "bundles": len(bundles),
        "complete_scenarios_checked": verification_domain(),
        "title_confusion": confusion.tolist(),
        "notice_types": dict(content),
        "scores": table,
        "interventions": dict(attacks),
        "bounds": optimum(bundles),
        "value_vs": {
            p: compare(costs["value"], costs[p], draws)
            for p in ("fixed", "facts", "low_gap")
        },
    }


if __name__ == "__main__":
    write("results", report())
    write("example-receipt", discover(make(3, 0)[0]))
