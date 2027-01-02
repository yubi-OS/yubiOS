"""Q59 finite source pilot. Run with Python 3.12, no network or vector labels.

Facts: 2 * site + direction. Sites 0/1/2 are North/South/either.
Rule cards: 3 * site + status. 0/1/2 mean actual/plan/quotation.
The distractor is card 6. A missing observation is never an assertion.
"""

import itertools
import json
from collections import Counter
from functools import cache
from pathlib import Path

from q57_ledger import SUPPORT
from q58_runtime import SourceIndex

QUERY = "On Wednesday morning at North, Vian sent exactly 3 bowls to Petra."
PAIRS = ((0, 1), (0, 2), (1, 2))
PARTS = ("000", "001", "010", "011", "012")
BLANK = (None,) * 6
RULES = tuple(
    p
    for a, b in itertools.product(range(3), repeat=2)
    for p in itertools.permutations((a, b + 3, 6))
)


def design():
    for facts, policy in itertools.product(
        itertools.product(range(6), repeat=3), RULES
    ):
        yield facts + policy


def render(row):
    lines = []
    for i, value in enumerate(row[:3]):
        site, reverse = divmod(value, 2)
        a, b = ("Vian", "Petra") if reverse else ("Petra", "Vian")
        when = "Wednesday morning" + (" at North", " at South", "")[site]
        lines.append(
            f"Exactly 3 bowls were sent to {b} by {a} on {when}."
            if i == 1
            else f"On {when}, {a} sent exactly 3 bowls to {b}."
        )
    for card in row[3:]:
        if card == 6:
            lines.append(
                "On Wednesday morning at North, Vian sent exactly 3 lamps to Petra."
            )
            continue
        site, kind = divmod(card, 3)
        verb = "were planned" if kind == 1 else "occurred"
        location = ("North", "South")[site]
        rule = f"Fewer than two shipments of bowls between Vian and Petra {verb} on Wednesday morning at {location}."
        lines.append(f'"{rule}"' if kind == 2 else rule)
    return lines


# Finite input alphabet at known positions. Check charged reads against it.
CARDS = tuple(
    {render((v % 6,) * 3 + (v,) * 3)[i]: v for v in range(6 if i < 3 else 7)}
    for i in range(6)
)


def solve(lines):
    """Extend Q58 bindings to joint occurrence partitions for this fragment."""
    if len(lines) != 6 or any(line not in CARDS[i] for i, line in enumerate(lines)):
        raise ValueError("unsupported pilot sentence")
    if tuple(CARDS[i][lines[i]] for i in range(3, 6)) not in RULES:
        raise ValueError("invalid policy deck")
    result = SourceIndex(lines).answer(QUERY)
    if result.get("records") != [0, 1, 2] or not result["certificate"]:
        raise ValueError("out of pilot scope")
    facts = [s for s in result["spans"] if s["kind"] == "fact"]
    bounded = {tuple(s["keys"][0]) for s in result["spans"] if s["kind"] == "license"}
    envelope = set()
    for trial in result["certificate"]["trials"]:
        if trial["result"] == "inconsistent":
            continue
        slots = [
            tuple(f["keys"][i])
            for f, i in zip(facts, trial["key_indices"], strict=True)
        ]
        ok = set(PARTS)
        for i, j in PAIRS:
            if (
                slots[i] != slots[j]
                or facts[i]["parsed"]["actor"] != facts[j]["parsed"]["actor"]
            ):
                ok = {p for p in ok if p[i] != p[j]}
            elif slots[i] in bounded:
                ok = {p for p in ok if p[i] == p[j]}
        envelope.update(itertools.product(ok, SUPPORT[trial["result"]]))
    projections = {p for p, _ in envelope}
    return result["prediction"], tuple(sorted(projections)), tuple(sorted(envelope))


@cache
def reference(facts, north, south):
    """Exhaustively distribute each total over zero to three occurrences.

    All assertions and the question concern exactly three. Unasserted other
    totals can be replaced by zero. Three positive occurrences suffice to
    realize every partition of three reports. Repeated witnesses are legal.
    """
    truth, groups, envelope = set(), set(), set()
    possible = list(itertools.product(range(4), repeat=2))
    for n, s in itertools.product(possible, repeat=2):
        if (north and sum(n) > 1) or (south and sum(s) > 1):
            continue
        choice = [
            [
                (site, f % 2, i)
                for site, counts_here in enumerate((n, s))
                if f // 2 in (site, 2)
                for i in range(counts_here[f % 2])
            ]
            for f in facts
        ]
        for witnesses in itertools.product(*choice):
            truth.add(bool(n[1]))
            ids = {}
            part = "".join(str(ids.setdefault(w, len(ids))) for w in witnesses)
            groups.add(part)
            envelope.add((part, bool(n[1])))
    verdict = {
        (False,): "contradicted",
        (True,): "supported",
        (False, True): "unknown",
        (): "inconsistent",
    }[tuple(sorted(truth))]
    return verdict, tuple(sorted(groups)), tuple(sorted(envelope))


def pairwise(parts):
    """All partitions satisfying the exact marginal pair constraints."""
    return tuple(
        p
        for p in PARTS
        if all((p[i] == p[j]) in {q[i] == q[j] for q in parts} for i, j in PAIRS)
    )


def without(row, i):
    return row[:i] + (None,) + row[i + 1 :]


def children(obs, slot):
    seen = {c // 3 for c in obs[3:] if c is not None}
    options = range(6) if slot < 3 else (c for c in range(7) if c // 3 not in seen)
    for c in options:
        yield obs[:slot] + (c,) + obs[slot + 1 :]


def optimize(labels):
    """Minimize the sum of acquisition counts across compatible completions.

    The recursion uses only observed card positions and contents, the public
    design and its logical response function. No case-specific oracle mask.
    """

    @cache
    def plan(obs):
        if None not in obs:
            return 1, 0, None, labels[obs]
        options = []
        for slot, x in enumerate(obs):
            if x is not None:
                continue
            states = [plan(c) for c in children(obs, slot)]
            size = sum(p[0] for p in states)
            answers = {p[3] for p in states}
            if len(answers) == 1 and None not in answers:
                return size, 0, None, answers.pop()
            options.append((size + sum(p[1] for p in states), slot))
        cost, slot = min(options)
        return size, cost, slot, None

    return plan


def max_coverage(plan):
    """Optimize number certified separately for each possible budget."""

    @cache
    def best(obs):
        size, _, _, answer = plan(obs)
        length = obs.count(None)
        if answer is not None:
            return (size,) * (length + 1)
        counts = [0] * length
        for slot, x in enumerate(obs):
            if x is not None:
                continue
            branches = [best(c) for c in children(obs, slot)]
            for k, hits in enumerate(zip(*branches, strict=True)):
                counts[k] = max(counts[k], sum(hits))
        return (0, *counts)

    result = best(BLANK)
    best.cache_clear()
    return result


def read(plan, fetch, budget=6, order=None):
    """Execute solely via a charged fetch callback. Missing selected slot stops."""
    obs = BLANK
    trace = []
    while True:
        _, _, slot, answer = plan(obs)
        if answer is not None or len(trace) >= budget:
            return answer, trace
        if order is not None:
            slot = order[len(trace)]
        value = CARDS[slot].get(fetch(slot))
        trace.append(slot)
        candidate = obs[:slot] + (value,) + obs[slot + 1 :]
        if value is None or candidate not in children(obs, slot):
            return None, trace
        obs = candidate


def minimum(plan, row):
    for n in range(7):
        for keep in itertools.combinations(range(6), n):
            obs = tuple(v if i in keep else None for i, v in enumerate(row))
            if plan(obs)[3] is not None:
                return keep
    raise AssertionError("complete bundle has no answer")


def summarize(costs):
    return {
        "mean_reads": round(sum(costs) / len(costs), 6),
        "delivered_by_budget": [sum(c <= b for c in costs) for b in range(7)],
    }


def evaluate(labels):
    plan = optimize(labels)
    costs = {
        name: [] for name in ("oracle", "adaptive", "facts_first", "policies_first")
    }
    examples = []
    critical = Counter()
    for row, target in labels.items():
        lines = render(row)
        certificate = minimum(plan, row)
        costs["oracle"].append(len(certificate))
        for name, order in (
            ("adaptive", None),
            ("facts_first", range(6)),
            ("policies_first", (3, 4, 5, 0, 1, 2)),
        ):
            answer, trace = read(plan, lines.__getitem__, order=order)
            if answer != target or len(trace) < len(certificate):
                raise AssertionError((row, name, answer, target))
            costs[name].append(len(trace))
            if name == "adaptive" and len(trace) > len(certificate) and not examples:
                examples.append(
                    {
                        "cards": row,
                        "answer": target,
                        "oracle": certificate,
                        "adaptive": trace,
                    }
                )
        for i in range(6):
            ans = plan(without(row, i))[3]
            if ans is None:
                critical["fact" if i < 3 else "policy"] += 1
            elif ans != target:
                raise AssertionError("unsafe missing evidence decision")
    if plan(BLANK)[:2] != (len(labels), sum(costs["adaptive"])):
        raise AssertionError("Bellman cost mismatch")
    maxima = max_coverage(plan)
    plan.cache_clear()
    return {
        "optimal_by_budget": maxima,
        "comparison": {name: summarize(c) for name, c in costs.items()},
        "defer_if_one_withheld": dict(critical),
        "oracle_gap_example": examples,
    }


def report():
    all_answers = {}
    status, multiplicity = Counter(), Counter()
    pair_over, extra, lost_coupling = 0, 0, 0
    for row in design():
        claim, parts, envelope = solve(render(row))
        if (claim, parts, envelope) != reference(row[:3], 0 in row[3:], 3 in row[3:]):
            raise AssertionError(row)
        all_answers[row] = claim, parts, (claim, parts), envelope
        lost_coupling += len(envelope) < len(SUPPORT[claim]) * len(parts)
        status[claim] += 1
        multiplicity[len(parts)] += 1
        loose = pairwise(parts)
        pair_over += loose != parts
        extra += len(loose) - len(parts)
    flip = Counter()
    for row, (claim, parts, _, _) in all_answers.items():
        claim2, parts2, _, _ = all_answers[(row[0] ^ 1,) + row[1:]]
        flip["claim_changed"] += claim2 != claim
        flip["partitions_changed"] += parts2 != parts
        if claim in {"supported", "unknown"}:
            flip["possible"] += 1
            flip["false_exclusion"] += claim2 in {"contradicted", "inconsistent"}
    return {
        "bundles": len(all_answers),
        "claim": dict(status),
        "partition_set_sizes": dict(multiplicity),
        "pairwise_overadmission_bundles": pair_over,
        "extra_partitions": extra,
        "claim_partition_coupled": lost_coupling,
        "first_role_flipped": dict(flip),
        "targets": {
            name: evaluate({row: val[i] for row, val in all_answers.items()})
            for i, name in enumerate(("claim", "partitions", "both", "envelope"))
        },
    }


if __name__ == "__main__":
    target = (
        Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q59/joint.json"
    )
    target.write_text(json.dumps(report(), indent=2, sort_keys=True) + "\n")
