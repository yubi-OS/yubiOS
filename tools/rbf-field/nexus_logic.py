"""Nexus validation. Hold a report fixed, then vary agreement and legal scope.

The generator and direct 81-world reference use no SSM code. Each statement
specifies or denies an exact positive total. Identities concern positive
witnesses only. This source-only check does not measure embedding accuracy.
"""

import hashlib
import itertools
import json
import sys
from collections import Counter
from pathlib import Path

RULES = ("actual", "planned", "quoted", "omitted")
VARIANTS = (
    "single",
    "duplicate",
    "reverse",
    "quoted_reverse",
    "elsewhere",
    "unspecified",
    "deny_forward",
    "deny_reverse",
)
VERBS = (
    ("send", "sent", "sent", "shipment"),
    ("mail", "mailed", "mailed", "mailing"),
    ("give", "gave", "given", "gift"),
    ("lend", "lent", "lent", "loan"),
    ("sell", "sold", "sold", "sale"),
    ("show", "showed", "shown", "display"),
)
ITEMS = ("pennants", "satchels", "thimbles", "stencils")


def fixture(block, rule, variant):
    """Return text only. Blocks vary wording, names, slot and quantity."""
    tag = chr(97 + block)
    a, b = "Rilona" + tag, "Elandra" + tag
    if block % 2:
        a, b = b, a
    verb, past, part, noun = VERBS[block % len(VERBS)]
    item = ITEMS[block // len(VERBS)]
    site, other = ("North", "South") if (block // 2) % 2 else ("South", "North")
    time = "Friday morning" if (block // 4) % 2 else "Saturday afternoon"
    scope = f"{time} at {site}"
    amount = f"{41 + block} {item}"

    def claim(reverse=False, denied=False, place=scope, passive=False):
        x, y = (b, a) if reverse else (a, b)
        if passive:
            prefix = "It is false that exactly" if denied else "Exactly"
            return f"{prefix} {amount} were {part} to {y} by {x} on {place}."
        action = "did not " + verb if denied else past
        return f"On {place}, {x} {action} exactly {amount} to {y}."

    passive = bool((block // 3) % 2)
    anchor = claim(passive=passive)
    companion = {
        "single": None,
        "duplicate": anchor if block < 12 else claim(passive=not passive),
        "reverse": claim(True, passive=not passive),
        "quoted_reverse": '"' + claim(True, passive=not passive) + '"',
        "elsewhere": claim(True, place=f"{time} at {other}", passive=not passive),
        "unspecified": claim(True, place=time, passive=not passive),
        "deny_forward": claim(denied=True, passive=not passive),
        "deny_reverse": claim(True, True, passive=not passive),
    }[variant]
    limit = (
        f"No more than one {noun} of {item} between {b} and {a} occurred on {scope}."
    )
    condition = {
        "actual": limit,
        "planned": limit.replace("occurred", "was planned"),
        "quoted": '"' + limit + '"',
        "omitted": None,
    }[rule]
    lines = [s for s in (anchor, companion, condition) if s]
    if block % 2:
        lines.reverse()
    return lines, [claim(passive=not passive), claim(True, passive=passive)]


def reference(rule, variant):
    """Enumerate totals, with the anchor site first. Only zero and equality
    to the named quantity are observable. 2 represents every other positive.
    A site omission means an existential choice of site, never the sum.
    """
    truths = [set(), set()]
    limited = rule == "actual"
    for forward, reverse, away, back in itertools.product(range(3), repeat=4):
        if forward != 1 or (limited and reverse != 0):
            continue
        if not {
            "single": True,
            "duplicate": forward == 1,
            "reverse": reverse == 1,
            "quoted_reverse": True,
            "elsewhere": back == 1,
            "unspecified": 1 in (reverse, back),
            "deny_forward": forward != 1,
            "deny_reverse": reverse != 1,
        }[variant]:
            continue
        truths[0].add(forward == 1)
        truths[1].add(reverse == 1)

    labels = {
        (): "inconsistent",
        (True,): "supported",
        (False,): "contradicted",
        (False, True): "unknown",
    }
    pair = None
    if variant == "duplicate":
        # Without a binding limit a total of at least two admits either
        # one occurrence or multiple occurrences in the same direction.
        pair = "same" if limited else "ambiguous"
    elif variant in ("reverse", "elsewhere", "unspecified"):
        pair = "distinct" if truths[0] else "inconsistent"
    return [labels[tuple(sorted(t))] for t in truths], pair


def cases():
    for i, rule, variant in itertools.product(range(24), RULES, VARIANTS):
        yield i, rule, variant, *fixture(i, rule, variant)


def seal():
    return hashlib.sha256(
        json.dumps(list(cases()), separators=(",", ":")).encode()
    ).hexdigest()


def report():
    from q58_runtime import SourceIndex, pair_status

    totals, labels, pairs, checks = Counter(), Counter(), Counter(), Counter()
    design = {rule: {} for rule in RULES}
    for block, rule, variant, lines, queries in cases():
        expected, relation = reference(rule, variant)
        index = SourceIndex(lines)
        answers = [index.answer(q) for q in queries]
        actual = [r["prediction"] for r in answers]
        totals["bundles"] += 1
        labels.update(actual)
        for q, r, goal in zip(queries, answers, expected, strict=True):
            totals["queries"] += 1
            totals["correct"] += r["prediction"] == goal
            totals["replayed"] += index.replay(q, r)
            if goal in ("supported", "unknown"):
                totals["possible"] += 1
                totals["false_exclusions"] += r["prediction"] in (
                    "contradicted",
                    "inconsistent",
                )
        if relation:
            observed = pair_status(answers[1])
            totals["pairs"] += 1
            totals["pair_correct"] += observed == relation
            pairs[observed] += 1
        # Withhold the first fact in source order after the full index exists.
        missing = index.answer(queries[1], available=answers[1]["records"][1:])
        checks["citation_trials"] += 1
        checks["citation_deferrals"] += (
            missing["prediction"] == "defer"
            and missing.get("reason") == "incomplete citations"
            and missing["certificate"] is None
        )
        if variant == "unspecified":
            low = index.answer(queries[1], budget=1)
            checks["budget_trials"] += 1
            checks["budget_deferrals"] += (
                low["prediction"] == "defer"
                and low.get("reason") == "binding budget exhausted"
                and low.get("required") == 2
                and low["certificate"] is None
            )
        if actual != expected or (relation and observed != relation):
            raise AssertionError((block, rule, variant, actual, expected, relation))
        design[rule][variant] = [*actual, relation]
    return {
        "inputs_sha256": seal(),
        "blocks": 24,
        "totals": totals,
        "labels": labels,
        "pairs": pairs,
        "defer_checks": checks,
        "columns": ["forward", "reverse", "positive_pair_if_applicable"],
        "per_block": design,
    }


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(report(), indent=2, sort_keys=True) + "\n")
