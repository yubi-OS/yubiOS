"""Fresh Q58 source validation. The panel and truth tables import no SSM code."""

import argparse
import hashlib
import itertools
import json
import math
import random
from collections import Counter, defaultdict
from functools import reduce
from operator import or_
from pathlib import Path
from typing import NamedTuple

SEED = 795813
WORDS = (
    ("send", "sent", "sent", "shipment"),
    ("mail", "mailed", "mailed", "mailing"),
    ("give", "gave", "given", "gift"),
    ("sell", "sold", "sold", "sale"),
    ("lend", "lent", "lent", "loan"),
)
ITEMS = ("tassels", "scarves", "kites", "trays", "pulleys", "baskets")
DAYS = ("Wednesday", "Sunday", "Thursday", "Monday", "Tuesday", "Saturday", "Friday")


class Fact(NamedTuple):
    # Slot bits are 1 for South and 2 for afternoon. Hide bits by disjunction.
    slot: int = 0
    direction: int = 0
    value: int = 2
    denied: bool = False
    hide: int = 0

    def slots(self):
        return [j for j in range(4) if (j ^ self.slot) & ~self.hide == 0]


# Each of the 8 directed totals has four states: zero, one item, a block-specific
# larger count, or any other positive count. No other value is queried. The bit
# at position w represents the entire world with base-four encoding w.
ALL = (1 << (4**8)) - 1


def column(coord, value):
    width = 4**coord
    repeats = ALL // ((1 << (4 * width)) - 1)
    return repeats * ((1 << width) - 1) << (value * width)


EQ = [[column(c, v) for v in range(4)] for c in range(8)]


def witness(f):
    sign = ALL if f.denied else 0
    return {s: EQ[2 * s + f.direction][f.value] ^ sign for s in f.slots()}


def reference(facts, limits, questions):
    """Intersect feasible worlds, then evaluate every joint positive witness."""
    masks = [witness(f) for f in facts]
    worlds = ALL
    for s in limits:
        worlds &= EQ[2 * s][0] | EQ[2 * s + 1][0]
    for choices in masks:
        worlds &= reduce(or_, choices.values())
    calls = []
    for q in questions:
        yes = worlds & reduce(or_, witness(q).values())
        calls.append(
            "inconsistent"
            if not worlds
            else "supported"
            if yes == worlds
            else "contradicted"
            if not yes
            else "unknown"
        )
    positive = [i for i, f in enumerate(facts) if not f.denied and f.value]
    relations = {}
    unit = 0
    for i, j in itertools.combinations(positive, 2):
        same = different = different_integer = False
        for (s, a), (t, b) in itertools.product(masks[i].items(), masks[j].items()):
            if not worlds & a & b:
                continue
            if s != t or facts[i].direction != facts[j].direction:
                different = different_integer = True
            else:
                same = True
                if s not in limits:
                    different = True
                    if facts[i].value > 1:
                        different_integer = True
        unit += same and different and not different_integer
        relations[i, j] = (
            "inconsistent"
            if not worlds
            else "ambiguous"
            if same and different
            else "same"
            if same
            else "distinct"
        )
    return calls, relations, unit


def scenarios():
    # All fields are supplied in the intact version. Only the marked scope
    # fields are withheld in the paired observation, before rendering.
    a, b, c = Fact(hide=3), Fact(hide=1), Fact(hide=2)
    back = Fact(direction=1)
    unit = Fact(value=1)
    z = [Fact(s, value=0) for s in range(4)]
    yield "echo", [a, b, c], [0]
    yield "separate", [a, Fact(1, value=1, hide=1), c, z[2], z[3]], [0, 1]
    yield "pinned", [a, b, c, z[1], z[2], z[3]], [0]
    yield "pinned_open", [a, b, c, z[1], z[2], z[3]], []
    yield "reciprocal", [a, b, back, back._replace(hide=2)], []
    yield "collision", [a, b, back, back._replace(hide=2)], [0]
    yield "escape", [a, b, back, z[1]], [0, 2]
    yield "denial", [a, b, Fact(1, denied=True), z[2], z[3]], [0]
    yield "not_zero", [a, b, Fact(value=0, denied=True), z[1]._replace(hide=2)], [0]
    yield "unit_open", [unit, unit, Fact(1, 1, hide=3)], []
    yield "unit_bound", [unit, unit, Fact(1, 1, hide=3)], [0]
    yield "denied_total", [a, b, Fact(denied=True), z[2]], [0, 1]
    yield "two_sites", [a, b, Fact(1, 1, hide=1), Fact(1, 1, hide=3)], [0, 1]
    yield "two_shifts", [a, c, Fact(2, 1, hide=2), Fact(2, 1, hide=3)], [0, 2]
    yield "partial_overlap", [a, Fact(1, hide=2), Fact(2, hide=1), Fact(3)], [3]
    yield "bridge", [Fact(), Fact(1), b], [0, 1]
    yield "over_budget", [a] * 5, [0]


def bundle(block, name, facts, limits, masked):
    rng = random.Random(f"{SEED}-{block}-{name}")
    tag = chr(97 + block)
    x, y = "Unava" + tag, "Valen" + tag
    day, item = rng.choice(DAYS), rng.choice(ITEMS)
    if any(f.value == 1 for f in facts):
        item = rng.choice(("fish", "sheep", "aircraft", "deer"))
    if rng.randrange(2):
        x, y = y, x
    base, past, part, noun = rng.choice(WORDS)
    pivot = block % 4

    def clock(f):
        shift = (
            "morning or afternoon"
            if f.hide & 2
            else ("afternoon" if f.slot & 2 else "morning")
        )
        site = "" if f.hide & 1 else (" at South" if f.slot & 1 else " at North")
        return f"{day} {shift}{site}"

    def report(f):
        a, b = (y, x) if f.direction else (x, y)
        n = (0, 1, 17 + block)[f.value]
        if rng.randrange(2) and n != 1:
            prefix = "It is false that exactly" if f.denied else "Exactly"
            return f"{prefix} {n} {item} were {part} to {b} by {a} on {clock(f)}."
        action = "did not " + base if f.denied else past
        return f"On {clock(f)}, {a} {action} exactly {n} {item} to {b}."

    def bound(s, kind):
        return f"Fewer than two {noun}s of {item} between {y} and {x} {kind} on {clock(Fact(s))}."

    limits = [s ^ pivot for s in limits]
    fs = [f._replace(slot=f.slot ^ pivot, hide=f.hide if masked else 0) for f in facts]
    rows = [(report(f), f) for f in fs]
    rows.extend((bound(s, "occurred"), None) for s in limits)
    rows += [
        (bound(pivot, "were planned"), None),
        ('"' + bound(pivot, "occurred") + '"', None),
        ('"' + report(Fact(pivot, 1, denied=True)) + '"', None),
        (report(Fact(pivot, 1)).replace(item, "lamps"), None),
    ]
    rng.shuffle(rows)
    questions = [Fact(pivot, d) for d in (0, 1)]
    return {
        "block": block,
        "scenario": name,
        "mask": masked,
        "lines": [line for line, _ in rows],
        "facts": [f for _, f in rows if f],
        "positions": [i for i, (_, f) in enumerate(rows) if f],
        "limits": limits,
        "targets": questions,
        "queries": [report(q) for q in questions],
    }


def panel():
    for block, (name, facts, limits), masked in itertools.product(
        range(24), scenarios(), (False, True)
    ):
        yield bundle(block, name, facts, limits, masked)


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def expected(row):
    return reference(row["facts"], row["limits"], row["targets"])


def record(counts, gold, call):
    counts["n"] += 1
    counts["right"] += int(gold == call)
    counts["defer"] += int(call == "defer")
    counts["wrong"] += int(call != "defer" and call != gold)


def query_score(counts, gold, call):
    record(counts, gold, call)
    possible = gold in ("unknown", "supported")
    counts["possible"] += int(possible)
    counts["false_exclusion"] += int(
        possible and call in ("contradicted", "inconsistent")
    )


def completeness(row, queries, out):
    """Compare to the complete bundle only. Missing rows change the visible truth."""
    from q58_runtime import SourceIndex

    rows = row["lines"]
    index = SourceIndex(rows)
    reverse = [
        i for i, f in zip(row["positions"], row["facts"], strict=True) if f.direction
    ]
    clipped = rows.copy()
    p = reverse[0]
    clipped[p] = clipped[p].replace(f" {17 + row['block']} ", " some ")
    variants = {
        "omit_bound": [
            line
            for line in rows
            if not (line.startswith("Fewer") and " occurred " in line)
        ],
        "omit_one_reverse": [line for i, line in enumerate(rows) if i != p],
        "redact_count": clipped,
        "omit_both_reverse": [line for i, line in enumerate(rows) if i not in reverse],
    }
    for label, lines in variants.items():
        partial = SourceIndex(lines)
        for q in queries:
            out[label][partial.answer(q)["prediction"]] += 1
    for q in queries:
        out["missing_citation"][
            index.answer(q, available=set(range(len(rows))) - {p})["prediction"]
        ] += 1


def score():
    from q58_runtime import SourceIndex, relation

    cases = list(panel())
    gold = [expected(row) for row in cases]
    hashes = {
        "panel": digest(cases),
        "reference": digest([[a, sorted(b.items()), c] for a, b, c in gold]),
    }
    if hashes != {
        "panel": "ec555734bf76b1840ba9a764686f448ad55f9e0058caf52b3f945a0a54ce37e4",
        "reference": "25ea119cc60802a67e87f7ab15df750d3c7a894bb900f590a500b6685836a5e3",
    }:
        raise ValueError("Input or reference drifted")
    policies = {
        "default": {},
        "free": {"policy": "free"},
        "global": {"policy": "global"},
        "force_north": {"policy": "force_north"},
        "budget_1": {"budget": 1},
    }
    calls, pairs, by_mask, incomplete = [defaultdict(Counter) for _ in range(4)]
    confusion, pair_confusion, shifts, transitions = [Counter() for _ in range(4)]
    for (before, baseline, _), (after, alternate, _) in zip(
        gold[::2], gold[1::2], strict=True
    ):
        for a, b in zip(before, after, strict=True):
            shifts[f"{a} to {b}"] += 1
        for pair, b in alternate.items():
            transitions[f"{baseline[pair]} to {b}"] += 1
    details = []
    replayed = 0
    for row, (labels, truth, unit) in zip(cases, gold, strict=True):
        idx = SourceIndex(row["lines"])
        facts = row["facts"]
        mask = "masked" if row["mask"] else "intact"
        if not row["mask"] and row["scenario"] == "collision":
            completeness(row, row["queries"], incomplete)
        options = dict(policies)
        if math.prod(len(f.slots()) for f in facts) > 256:
            options["budget_1024"] = {"budget": 1024}
        trace = {}
        for key, kwargs in options.items():
            answers = [idx.answer(q, **kwargs) for q in row["queries"]]
            predictions = [answer["prediction"] for answer in answers]
            trace[key] = predictions
            for label, call in zip(labels, predictions, strict=True):
                query_score(calls[key], label, call)
                if key == "default":
                    query_score(by_mask[mask + "_queries"], label, call)
                    confusion[f"{label} to {call}"] += 1
            if key not in ("default", "budget_1024"):
                continue
            if key == "default":
                for q, answer in zip(row["queries"], answers, strict=True):
                    if answer["prediction"] == "defer":
                        continue
                    if answer["records"] != row["positions"] or not idx.replay(
                        q, answer
                    ):
                        raise AssertionError(
                            ("retrieval or replay", row["block"], row["scenario"])
                        )
                    replayed += 1
            result = answers[0]
            trace[key + "_pairs"] = []
            for (i, j), label in truth.items():
                call = relation(result, i, j)
                trace[key + "_pairs"].append(call)
                record(pairs[key], label, call)
                if key == "default":
                    record(by_mask[mask + "_pairs"], label, call)
                    pair_confusion[f"{label} to {call}"] += 1
                    if row["mask"] and call != "defer" and label != "inconsistent":
                        # Exploratory control. Leave the bound in place but show
                        # only the two mentions to isolate contextual evidence.
                        restricted = reference([facts[i], facts[j]], row["limits"], [])[
                            1
                        ][0, 1]
                        record(pairs["masked_pair_in_isolation"], label, restricted)
                        pairs["isolation_changes"][f"{restricted} to {label}"] += 1
            if key == "default" and row["scenario"] == "bridge" and row["mask"]:
                # Examine *all* feasible bindings in the measured certificate.
                k = next(i for i, f in enumerate(facts) if f.hide)
                spans = [s for s in result["spans"] if s["kind"] == "fact"]
                alternatives = set()
                for trial in result["certificate"]["trials"]:
                    if trial["result"] == "inconsistent":
                        continue
                    keys = [
                        s["keys"][j]
                        for s, j in zip(spans, trial["key_indices"], strict=True)
                    ]
                    matches = tuple(
                        i for i, v in enumerate(keys) if i != k and v == keys[k]
                    )
                    alternatives.add(matches)
                record(
                    pairs["bridge_exactly_one_of_two"],
                    {(i,) for i in range(3) if i != k},
                    alternatives,
                )
        details.append(trace)
    return {
        "hashes": dict(hashes, predictions=digest(details)),
        "bundles": len(cases),
        "families": len(list(scenarios())),
        "blocks": 24,
        "query_scores": calls,
        "pair_scores": pairs,
        "mask_scores": by_mask,
        "query_matrix": confusion,
        "pair_matrix": pair_confusion,
        "query_changes_after_mask": shifts,
        "pair_changes_after_mask": transitions,
        "unit_pairs_resolved_under_integer_assumption": sum(row[2] for row in gold),
        "complete_conflict_interventions": incomplete,
        "replayed_default_queries": replayed,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    results = score()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    print(results["query_scores"]["default"], results["pair_scores"]["default"])
