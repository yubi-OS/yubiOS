"""Fresh closed occupancy controls. No Q58 parser or solver in the reference."""

import hashlib
import itertools
import json
import random
import sys
from collections import Counter
from pathlib import Path

# Slots in order: morning North, morning South, afternoon North, afternoon South.
SLOTS = tuple(itertools.product(("morning", "afternoon"), ("North", "South")))
BOTH, ALL = (0, 1), (0, 1, 2, 3)
DESIGNS = {
    "triad": (2, (BOTH,)),
    "quad": (2, (BOTH, BOTH)),
    "two_shifts_one": (4, (ALL,)),
    "two_shifts_two": (4, (ALL, ALL)),
    "crossed": (4, (BOTH, (0, 2))),
    "specified_control": (2, ((0,), (1,))),
}
NAMES = (
    ("Nela", "Soran"),
    ("Anouk", "Piero"),
    ("Carys", "Rufus"),
    ("Hester", "Kamil"),
    ("Odile", "Virgil"),
    ("Iskra", "Willem"),
    ("Zosia", "Laszlo"),
    ("Rhea", "Mikel"),
)


def fixture(k, choices, block):
    actor, recipient = NAMES[block]
    n = block + 13

    def time(slots):
        shifts, sites = zip(*(SLOTS[i] for i in slots))
        shift = shifts[0] if len(set(shifts)) == 1 else "morning or afternoon"
        site = " at " + sites[0] if len(set(sites)) == 1 else ""
        return "Sunday " + shift + site

    def line(scope, a, b, passive=False):
        if passive:
            return f"Exactly {n} clasps were sent to {b} by {a} on {time(scope)}."
        return f"On {time(scope)}, {a} sent exactly {n} clasps to {b}."

    fixed = [(i,) for i in range(k)]
    facts = [
        line(scope, actor, recipient, (i + block) % 2)
        for i, scope in enumerate([*fixed, *choices])
    ]
    rules = [
        f"Fewer than two shipments of clasps between {recipient} and {actor} occurred on {time(s)}."
        for s in fixed
    ]
    order = list(range(len(facts) + len(rules)))
    random.Random(581309 + block).shuffle(order)
    queries = [
        line(s, a, b)
        for s in fixed
        for a, b in ((actor, recipient), (recipient, actor))
    ]
    return (
        [(facts + rules)[i] for i in order],
        queries,
        [order.index(i) for i in range(len(facts))],
    )


def reference(k, choices):
    # Distinct occupied slots identify the first k classes. Extra mentions
    # independently choose one matching slot, so no new class can be created.
    return {tuple(range(k)) + extras for extras in itertools.product(*choices)}


def pairs(parts):
    result = {}
    for i, j in itertools.combinations(range(len(next(iter(parts)))), 2):
        equality = {p[i] == p[j] for p in parts}
        result[i, j] = (
            "ambiguous"
            if len(equality) == 2
            else "same"
            if True in equality
            else "distinct"
        )
    return result


def rebuild(n, constraints, prefix=()):
    """Enumerate canonical set partitions satisfying just binary decisions."""
    if len(prefix) == n:
        yield prefix
        return
    for label in range(max(prefix, default=-1) + 2):
        if all(
            constraints[i, len(prefix)]
            in ("ambiguous", "same" if group == label else "distinct")
            for i, group in enumerate(prefix)
        ):
            yield from rebuild(n, constraints, prefix + (label,))


def extract(answer, positions):
    """Restore mention order after inference using only observed source indices."""
    if not answer.get("certificate"):
        return set()
    ix = [answer["records"].index(i) for i in positions]
    facts = [s for s in answer["spans"] if s["kind"] == "fact"]
    parts = set()
    for trial in answer["certificate"]["trials"]:
        if trial["result"] == "inconsistent":
            continue
        keys = [tuple(facts[i]["keys"][trial["key_indices"][i]]) for i in ix]
        labels = {}
        parts.add(tuple(labels.setdefault(key, len(labels)) for key in keys))
    return parts


def outcomes(parts, truth, k):
    return Counter(
        exact=int(parts == truth),
        extra=len(parts - truth),
        missed=len(truth - parts),
        count_forced=int(bool(parts) and all(len(set(p)) == k for p in parts)),
        all_attached=int(bool(parts) and all(set(p[k:]) <= set(p[:k]) for p in parts)),
    )


def cases():
    for name, (k, choices) in DESIGNS.items():
        for block in range(len(NAMES)):
            yield name, block, fixture(k, choices, block)


def seal():
    raw = json.dumps(list(cases()), separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def report():
    from q58_ledger import relation
    from q58_runtime import SourceIndex

    results = {}
    for name, (k, choices) in DESIGNS.items():
        truth = reference(k, choices)
        expected = pairs(truth)
        n = k + len(choices)
        binary = set(rebuild(n, expected))
        capped = {p for p in binary if len(set(p)) <= k}
        score = Counter()
        joint, binary_score, capped_score = Counter(), Counter(), Counter()
        for block in range(len(NAMES)):
            lines, queries, positions = fixture(k, choices, block)
            index = SourceIndex(lines)
            observed = []
            for i, query in enumerate(queries):
                answer = index.answer(query)
                score["queries"] += 1
                score["correct"] += answer["prediction"] == (
                    "supported" if i % 2 == 0 else "contradicted"
                )
                score["replayed"] += index.replay(query, answer)
                observed.append(extract(answer, positions))
            score["all_queries_exact"] += all(p == truth for p in observed)
            joint.update(outcomes(observed[0], truth, k))
            binary_score.update(outcomes(binary, truth, k))
            capped_score.update(outcomes(capped, truth, k))
            # Score each binary relation once per block on the last query.
            for (i, j), target in expected.items():
                score["pairs"] += 1
                actual = "defer"
                if answer.get("certificate"):
                    a, b = (answer["records"].index(positions[t]) for t in (i, j))
                    actual = relation(answer, a, b)
                score["pairs_correct"] += actual == target
        results[name] = {
            "slots": k,
            "reports": n,
            "blocks": len(NAMES),
            "checks": score,
            "truth_per_block": len(truth),
            "pair_only_per_block": len(binary),
            "joint": joint,
            "oracle_pairs": binary_score,
            "oracle_pairs_and_cap": capped_score,
        }
    return {"inputs_sha256": seal(), "designs": results}


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(report(), indent=2, sort_keys=True) + "\n")
