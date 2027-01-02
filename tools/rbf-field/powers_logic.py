"""Repeated forward premises in the controlled Nexus source fixtures, without vectors."""

import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from nexus_logic import RULES, fixture, reference
from q58_ledger import relation
from q58_runtime import SourceIndex

COUNTS = (1, 4, 8, 12, 24)


def report():
    by_count = {str(n): Counter() for n in COUNTS}
    labels = {rule: {} for rule in RULES}
    for block, rule, case in product(range(24), RULES, ("single", "reverse")):
        expected = reference(rule, case)[0]
        lines, queries = fixture(block, rule, case)
        anchor = fixture(block, "omitted", "single")[0][0]
        for n in COUNTS:
            data = [
                s for line in lines for s in ([line] * n if line == anchor else [line])
            ]
            idx = SourceIndex(data)
            answers = [idx.answer(q) for q in queries]
            pair = [a["prediction"] for a in answers]
            if pair != expected or data.count(anchor) != n:
                raise AssertionError((block, rule, case, n, pair))
            labels[rule][case] = pair
            stats = by_count[str(n)]
            stats.update(
                bundles=1,
                indexed_lines=len(data),
                correct=2,
                fact_citations=sum(len(a["records"]) for a in answers),
            )
            for q, a in zip(queries, answers, strict=True):
                stats["replays"] += idx.replay(q, a)
            if data[::-1] != data:
                reverse = SourceIndex(data[::-1])
                stats["permuted_queries"] += 2
                stats["permutation_changes"] += sum(
                    reverse.answer(q)["prediction"] != pred
                    for q, pred in zip(queries, pair, strict=True)
                )
            available = answers[1]["records"].copy()
            available.remove(data.index(anchor))
            missing = idx.answer(queries[1], available=available)
            stats["withheld_forward_deferrals"] += (
                missing.get("reason") == "incomplete citations"
                and missing["prediction"] == "defer"
                and missing["certificate"] is None
            )
            if n > 1 and case == "single":
                stats["duplicates_" + relation(answers[0], 0, 1)] += 1
            if rule == "actual":
                # Before indexing, silence about the rule is undetectable.
                keep = [s for s in data if not s.startswith("No more than one ")]
                after = SourceIndex(keep).answer(queries[1])["prediction"]
                if (
                    len(keep) != len(data) - 1
                    or after != reference("omitted", case)[0][1]
                ):
                    raise AssertionError("unexpected lost-rule response")
                stats[pair[1] + "_to_" + after] += 1
    totals = Counter()
    for stats in by_count.values():
        totals.update(stats)
    return {
        "counts": by_count,
        "labels_forward_reverse": labels,
        "totals": totals,
    }


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(report(), sort_keys=True, indent=2) + "\n")
