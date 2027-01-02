"""Post-replication diagnostics. See q58v/FOLLOWUP.md for the separate design."""

import sys
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path

from q53_data import load, save, sha
from q58_runtime import SourceIndex, relation
from q58v_data import WAVES, D
from q58v_partitions import extract, pairs, rebuild
from q58v_worlds import expected, panel, reference


def joined(root):
    # Audit actual inferences, including both decoded frames. No reranking.
    seal = load(D / "seal.json")
    if (
        sha(root / "blind.json") != seal["blind"]
        or sha(root / "worlds.json") != load(D / "design.json")["hashes"]["worlds"]
    ):
        raise ValueError("changed assignments")
    results = {}
    choices = iter(load(root / "blind.json"))
    data = load(root / "worlds.json")
    for wave in WAVES:
        by_family = defaultdict(Counter)
        for rows in data[wave]:
            full = next(choices)["full"]["readings"]
            for family in ("copy", "open", "parallel", "return"):
                i, j = [i for i, r in enumerate(rows) if r["family"] == family]
                linked = full[i]["cluster"] == full[j]["cluster"]
                accurate = all(full[k]["frame"] == rows[k]["gold"] for k in (i, j))
                by_family[family].update(
                    pairs=1,
                    joined=int(linked),
                    both_right=int(accurate),
                    joined_and_both_right=int(accurate and linked),
                )
        results[wave] = by_family
    if next(choices, None) is not None:
        raise ValueError("unused decisions")
    return results


def witnesses():
    sizes = Counter()
    families = defaultdict(Counter)
    checks = 0
    for row in panel():
        if not row["mask"]:
            continue
        facts = row["facts"]
        for (i, j), target in expected(row)[1].items():
            if target != "same":
                continue
            extra = [k for k in range(len(facts)) if k not in (i, j)]
            costs = []
            for n in range(len(extra) + 1):
                for chosen in combinations(extra, n):
                    ids = sorted((i, j, *chosen))
                    keep = [row["positions"][k] for k in ids]
                    subset = [
                        f
                        for k, f in enumerate(row["lines"])
                        if k not in row["positions"] or k in keep
                    ]
                    result = SourceIndex(subset).answer(row["queries"][0])
                    pair = ids.index(i), ids.index(j)
                    actual = relation(result, *pair)
                    oracle = reference([facts[k] for k in ids], row["limits"], [])[1][
                        pair
                    ]
                    if oracle != actual:
                        raise ValueError("subset disagreement")
                    checks += 1
                    if actual == target:
                        costs.append(n)
            sizes[min(costs)] += 1
            families[row["scenario"]][min(costs)] += 1
    return {"comparisons": checks, "minimum": sizes, "families": families}


def canonical(slots):
    # Restricted-growth labels in the original report order.
    order = list(dict.fromkeys(slots))
    return tuple(order.index(s) for s in slots)


def has_assignment(groups, allowed):
    """Identical affirmative totals only, with one occurrence allowed per slot."""
    choices = {}
    for group, slots in zip(groups, allowed, strict=True):
        choices.setdefault(group, set(slots)).intersection_update(slots)
    return any(
        len(set(placements)) == len(choices)
        for placements in product(*choices.values())
    )


def unanchored():
    # 0, 1, 2 are Wednesday morning North, morning South, afternoon North.
    scopes = {"M": (0, 1), "N": (0, 2)}
    phrasing = {"M": "morning", "N": "morning or afternoon at North"}
    summaries = {}
    supports = []
    for pattern in ("MMMN", "MMNN"):
        truth = {canonical(slots) for slots in product(*(scopes[c] for c in pattern))}
        supports.append(truth)
        binary = pairs(truth)
        cap = max(len(set(p)) for p in truth)
        projected = set(rebuild(len(pattern), binary))
        capped = {p for p in projected if len(set(p)) <= cap}
        allowed = [scopes[c] for c in pattern]
        assigned = {p for p in projected if has_assignment(p, allowed)}
        if not truth <= capped or cap != 3 or set(binary.values()) != {"ambiguous"}:
            raise ValueError("unexpected design")
        score = Counter()
        for i in range(8):
            left, right = "Elara" + chr(97 + i), "Torin" + chr(97 + i)
            count = i + 29

            def report(when, passive, left=left, right=right, count=count):
                if passive:
                    return f"Exactly {count} rivets were mailed to {right} by {left} on Wednesday {when}."
                return f"On Wednesday {when}, {left} mailed exactly {count} rivets to {right}."

            lines = [report(phrasing[c], (j + i) % 2) for j, c in enumerate(pattern)]
            for when in ("morning at North", "morning at South", "afternoon at North"):
                lines.append(
                    f"On Wednesday {when}, there was at most one mailing of rivets between {right} and {left}."
                )
            query = report("morning at North", False)
            index = SourceIndex(lines)
            answer = index.answer(query)
            observations = extract(answer, range(4))
            correct = sum(relation(answer, *p) == kind for p, kind in binary.items())
            score.update(
                blocks=1,
                exact=int(observations == truth),
                pairs=correct,
                replayed=int(index.replay(query, answer)),
            )
        summaries[pattern] = {
            "cases": score,
            "cap": cap,
            "possible": len(truth),
            "pair_only": len(projected),
            "pair_and_cap": len(capped),
            "assignment_control": len(assigned),
            "assignment_disagreements": len(assigned ^ truth),
            "spurious_even_with_cap": sorted(capped - truth),
            "missed": len(truth - capped),
        }
    return {
        "designs": summaries,
        "only_MMMN": sorted(supports[0] - supports[1]),
        "only_MMNN": sorted(supports[1] - supports[0]),
    }


def score(root):
    save(
        root / "followup.json",
        {"linked": joined(root), "witnesses": witnesses(), "capacity": unanchored()},
    )


if __name__ == "__main__":
    score(Path(sys.argv[1]))
