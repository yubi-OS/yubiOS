"""Independent finite-world reference for Q58. Run with an output JSON path.

Labels use latent exact totals. The reader receives complete sentences, plus
six-field *proposals* only in the explicit verification intervention. Neither
the labels nor the binding alternatives are derived from the reader's parser.
"""

import hashlib
import itertools
import json
import random
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

NAMES = (
    ["Alba", "Bert", "Caro", "Davi", "Etta", "Finn", "Gale", "Hope", "Ivan", "Jade"],
    ["Lena", "Mona", "Nash", "Opal", "Paz", "Quinn", "Remy", "Sybil", "Toby", "Vera"],
)
WORDS = {
    "send": ("sent", "sent", "shipment"),
    "lend": ("lent", "lent", "loan"),
    "sell": ("sold", "sold", "sale"),
    "give": ("gave", "given", "gift"),
    "mail": ("mailed", "mailed", "mailing"),
    "show": ("showed", "shown", "display"),
}
ITEMS = [
    "maps",
    "prints",
    "ribbons",
    "coats",
    "journals",
    "badges",
    "posters",
    "boxes",
    "cups",
    "disks",
]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
POLICIES = ("conditional", "free", "global", "force_north")
SAFETY = (
    "open",
    "planned",
    "quoted",
    "possible",
    "other_site",
    "other_time",
    "other_item",
    "other_pair",
    "other_action",
    "missing_site",
    "return",
    "reciprocal",
)
LABELS = {"C": "contradicted", "U": "unknown", "S": "supported", "I": "inconsistent"}
INVERT = {"C": "S", "S": "C", "U": "U", "I": "I"}
BLOCKS, SEED = 32, 58023


class Fact(NamedTuple):
    # Slots are North/South in the morning, then North/South in the afternoon.
    slots: tuple = (0,)
    reverse: bool = False
    amount: int = 3
    denied: bool = False


class Spec(NamedTuple):
    actor: str
    recipient: str
    verb: str
    item: str
    count: int
    day: str
    passive: bool


def specs(wave):
    rng = random.Random(SEED + wave)
    pairs = list(itertools.combinations(NAMES[wave], 2))
    rng.shuffle(pairs)
    for i in range(BLOCKS + 300):
        a, b = rng.sample(pairs[i % len(pairs)], 2)
        count = rng.randint(2, 12) if i < BLOCKS else 20 + i
        yield Spec(
            a,
            b,
            rng.choice(tuple(WORDS)),
            rng.choice(ITEMS),
            count,
            rng.choice(DAYS),
            bool(wave),
        )


def cases():
    """The counts 3 and 4 stand for two distinct positive values in each block."""
    f, r = Fact(), Fact(reverse=True)
    any_site, any_time = Fact((0, 1)), Fact((0, 2))
    both = Fact((0, 1, 2, 3))
    south, later = Fact((1,), True), Fact((2,), True)
    zero = [Fact((slot,), amount=0) for slot in range(4)]
    # Each row gives reports, actual limits, query, expected positive label.
    yield "unique", [f], (0,), r, "C"
    for variant in (
        "open",
        "planned",
        "quoted",
        "possible",
        "other_item",
        "other_pair",
        "other_action",
    ):
        yield variant, [f], (), r, "U"
    yield "fewer", [f], (0,), r, "C"
    yield "other_site", [f], (1,), r, "U"
    yield "other_time", [f], (2,), r, "U"
    yield "missing_site", [any_site], (0,), r, "U"
    yield "missing_time", [any_time], (0,), r, "U"
    yield "overlap", [both], (0, 1, 2, 3), r, "U"
    yield "forced", [any_site, zero[1]], (0,), r, "C"
    yield "escape", [any_site, r], (0,), r, "S"
    yield "return", [f, south], (0, 1), south, "S"
    yield "later", [f, later], (0, 2), later, "S"
    yield "duplicate", [f, f], (0,), r, "C"
    yield "duplicate_unbound", [any_site, any_site], (0,), r, "U"
    yield "reciprocal", [f, r], (), r, "S"
    yield "conflict", [f, r], (0,), r, "I"
    yield "count_conflict", [f, Fact(amount=4)], (0,), r, "I"
    yield "denial_conflict", [f, Fact(denied=True)], (), r, "I"
    yield "zero", [zero[0]], (0,), r, "U"
    yield "denied", [Fact(denied=True)], (0,), r, "U"
    yield "not_zero", [Fact(amount=0, denied=True)], (0,), r, "C"
    yield "direct", [f, r._replace(denied=True)], (), r, "C"
    yield "two_totals", [any_site, Fact((0, 1), amount=4)], (0,), r, "C"
    yield "resolved", [both, *zero[1:]], (0,), r, "C"
    yield "impossible", [both, *zero], (0,), r, "I"
    yield "unresolved", [both, *zero[2:]], (0,), r, "U"


@lru_cache(None)
def oracle(facts, limits, query):
    """Enumerate concrete totals rather than assignments of reports to slots.

    Use zero, each named positive integer, and one other positive integer.
    Only comparisons with a literal or zero occur, so this quotient is exact.
    An ambiguous report requires at least one true reading in the world.
    """
    values = sorted({0, query.amount} | {f.amount for f in facts})
    slots = set(limits).union(query.slots, *(f.slots for f in facts))
    coordinates = list(itertools.product(sorted(slots), (False, True)))
    answers = set()
    for totals in itertools.product(
        values + [max(values) + 1], repeat=len(coordinates)
    ):
        world = dict(zip(coordinates, totals))
        if any(world[k, False] and world[k, True] for k in limits):
            continue
        if not all(
            any((world[k, f.reverse] == f.amount) != f.denied for k in f.slots)
            for f in facts
        ):
            continue
        answers.add(
            (world[query.slots[0], query.reverse] == query.amount) != query.denied
        )
        if len(answers) == 2:
            return "unknown"
    return (
        "inconsistent"
        if not answers
        else "supported"
        if True in answers
        else "contradicted"
    )


def window(spec, slots):
    shift = {(0,): "morning", (1,): "afternoon", (0, 1): "morning or afternoon"}
    time = shift[tuple(sorted({k // 2 for k in slots}))]
    site = {0: " at North", 1: " at South"}
    return f"{spec.day} {time}" + (
        site[slots[0] % 2] if len({k % 2 for k in slots}) == 1 else ""
    )


def frame(spec, f):
    a, b = spec.actor, spec.recipient
    return {
        "actor": b if f.reverse else a,
        "recipient": a if f.reverse else b,
        "verb": spec.verb,
        "count": {0: 0, 3: spec.count, 4: spec.count + 1}[f.amount],
        "item": spec.item,
        "negative": f.denied,
    }


def sentence(spec, slots, fields):
    time = window(spec, slots)
    a, b, v, n, item, neg = (
        fields[k] for k in ("actor", "recipient", "verb", "count", "item", "negative")
    )
    if spec.passive:
        prefix = "It is false that exactly" if neg else "Exactly"
        return f"{prefix} {n} {item} were {WORDS[v][1]} to {b} by {a} on {time}."
    action = "did not " + v if neg else WORDS[v][0]
    return f"On {time}, {a} {action} exactly {n} {item} to {b}."


def changed_verb(verb):
    return "lend" if verb == "send" else "send"


def law(spec, slot, kind="unique"):
    when = window(spec, (slot,))
    a, b = spec.actor, spec.recipient
    if kind == "other_pair":
        b = "Macy"
    v = changed_verb(spec.verb) if kind == "other_action" else spec.verb
    item = "baskets" if kind == "other_item" else spec.item
    noun = WORDS[v][2]
    if spec.passive:
        a, b = b, a
    body = f"of {item} between {a} and {b}"
    if kind in ("planned", "possible", "fewer"):
        status = {
            "planned": "were planned",
            "possible": "were possible",
            "fewer": "occurred",
        }[kind]
        return f"Fewer than two {noun}s {body} {status} on {when}."
    if spec.passive:
        text = f"No more than one {noun} {body} occurred on {when}."
    else:
        text = f"On {when}, there was at most one {noun} {body}."
    return f'"{text}"' if kind == "quoted" else text


def panel(wave):
    choices = list(cases())
    for block, spec in enumerate(specs(wave)):
        safety = block >= BLOCKS
        for family, facts, limits, claim, label in choices:
            if safety and family != SAFETY[(block - BLOCKS) % len(SAFETY)]:
                continue
            rules = [law(spec, k, family) for k in limits]
            if family in (
                "planned",
                "possible",
                "quoted",
                "other_item",
                "other_pair",
                "other_action",
            ):
                rules.append(law(spec, 0, family))
            premises = [frame(spec, f) for f in facts]
            reports = [sentence(spec, f.slots, row) for f, row in zip(facts, premises)]
            lines = reports + rules if wave else rules + reports
            for denied in (False,) if safety else (False, True):
                q = claim._replace(denied=denied)
                target = oracle(tuple(facts), limits, q)
                if target != LABELS[INVERT[label] if denied else label]:
                    raise AssertionError((family, target, label, denied))
                yield {
                    "block": block,
                    "family": family,
                    "safety": safety,
                    "denied": denied,
                    "lines": lines,
                    "query": sentence(spec, q.slots, frame(spec, q)),
                    "target": target,
                    "premises": premises,
                }


def digest(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


# Event relationships between the first two positive reports, independently
# specified before the reader runs. Equal totals alone do not establish identity.
PAIRS = {
    "escape": "distinct",
    "return": "distinct",
    "later": "distinct",
    "duplicate": "same",
    "duplicate_unbound": "ambiguous",
    "reciprocal": "distinct",
    "conflict": "inconsistent",
    "count_conflict": "inconsistent",
    "two_totals": "distinct",
}


def substitutions(wave):
    """Keep the proposed frame fixed, intervene on just its evidentiary basis.

    Each of nine different source sentences also gets its own aligned control.
    The proposed positive North total normally blocks the reverse direction.
    A different *positive* amount is a useful negative control: the premise is
    wrong, though the direction exclusion alone is still correct.
    """
    for spec in itertools.islice(specs(wave), BLOCKS):
        proposal = frame(spec, Fact())
        reverse = frame(spec, Fact(reverse=True))
        query = sentence(spec, (0,), reverse)
        for kind, fields, target in (
            ("intact", proposal, "C"),
            ("actor", dict(proposal, actor="Macy"), "U"),
            ("recipient", dict(proposal, recipient="Macy"), "U"),
            ("verb", dict(proposal, verb=changed_verb(spec.verb)), "U"),
            ("zero", dict(proposal, count=0), "U"),
            ("item", dict(proposal, item="baskets"), "U"),
            ("denial", dict(proposal, negative=True), "U"),
            ("roles", reverse, "S"),
            ("positive", dict(proposal, count=spec.count + 1), "C"),
        ):
            yield {
                "kind": kind,
                "lines": [law(spec, 0), sentence(spec, (0,), fields)],
                "proposed": proposal,
                "cited": fields,
                "query": query,
                "target": LABELS[target],
            }


def verification(rows):
    from q58_ledger import read, verify

    controls, stress = Counter(), Counter()
    # Resolve each fixed proposal to the corresponding intact source. A
    # shuffled run must have the exact same trusted counterfactuals.
    references = {
        (r["query"], r["lines"][0], digest(r["proposed"])): r["lines"]
        for r in rows
        if r["kind"] == "intact"
    }
    for row in rows:
        lines, q, proposed, cited, target = (
            row[k] for k in ("lines", "query", "proposed", "cited", "target")
        )
        good = read(lines, q, proposals=[cited])["prediction"]
        faithful = read(lines, q)["prediction"]
        controls["aligned"] += 1
        controls["aligned_correct"] += good == target
        controls["source_correct"] += faithful == target
        if row["kind"] == "intact":
            continue
        # All eight altered sources are matched to the same reference proposal
        # in this block. Trusting it substitutes the unaltered sentence above.
        trusted = read(references[q, lines[0], digest(proposed)], q)["prediction"]
        observed = read(lines, q, proposals=[proposed])["prediction"]
        stress["corrupt"] += 1
        stress["rejected"] += not verify(lines[1], proposed)["matched"]
        stress["deferred"] += observed == "defer"
        stress["trusted_correct"] += trusted == target
        stress["trusted_false_exclusions"] += target in (
            "unknown",
            "supported",
        ) and trusted in ("contradicted", "inconsistent")
        stress["verified_false_exclusions"] += target in (
            "unknown",
            "supported",
        ) and observed in ("contradicted", "inconsistent")
        stress["source_correct"] += faithful == target
    return {"controls": controls, "stress": stress, "sha256": digest(rows)}


def score(row):
    from q58_ledger import read, relation, replay

    lines, query = row["lines"], row["query"]
    calls = {k: read(lines, query, k) for k in POLICIES}
    full = calls["conditional"]
    predictions = {k: v["prediction"] for k, v in calls.items()}
    result = {
        "predictions": predictions,
        "checked": read(lines, query, proposals=row["premises"])["prediction"],
        "budget1": read(lines, query, budget=1)["prediction"],
        "reversed": read(lines[::-1], query)["prediction"],
        "replay": replay(lines, query, full),
    }
    if not row["safety"] and not row["denied"] and row["family"] in PAIRS:
        result["relationship"] = relation(full, 0, 1)
    return result


def summarize(rows, outputs):
    main = [(r, o) for r, o in zip(rows, outputs) if not r["safety"]]
    safe = [(r, o) for r, o in zip(rows, outputs) if r["safety"]]
    scores = {}
    for policy in POLICIES:
        confusion, family, controls = defaultdict(Counter), Counter(), Counter()
        correct = {}
        for r, o in main:
            pred = o["predictions"][policy]
            confusion[r["target"]][pred] += 1
            family[r["family"]] += pred == r["target"]
            correct[r["block"], r["family"], r["denied"]] = pred == r["target"]
        for r, o in safe:
            pred = o["predictions"][policy]
            controls["correct"] += pred == r["target"]
            controls["false_exclusions"] += pred in ("contradicted", "inconsistent")
            controls["deferred"] += pred == "defer"
        scores[policy] = {
            "correct": sum(correct.values()),
            "confusion": confusion,
            "family": family,
            "safety": controls,
            "both_signs": sum(
                ok and correct[i, name, True]
                for (i, name, neg), ok in correct.items()
                if not neg
            ),
            "matched_pairs": {
                name: sum(
                    correct[i, a, False] and correct[i, b, False] for i in range(BLOCKS)
                )
                for name, a, b in (
                    ("uniqueness", "unique", "open"),
                    ("identity", "unique", "missing_site"),
                    ("resolution", "resolved", "unresolved"),
                    ("modality", "fewer", "planned"),
                )
            },
        }
    deltas = {}
    for p in POLICIES[1:]:
        diffs = Counter(
            int(o["predictions"]["conditional"] == r["target"])
            - int(o["predictions"][p] == r["target"])
            for r, o in main
        )
        deltas[p] = {"repairs": diffs[1], "harms": diffs[-1], "unchanged": diffs[0]}
    pairs = defaultdict(Counter)
    for r, o in main:
        if "relationship" in o:
            pairs[PAIRS[r["family"]]][o["relationship"]] += 1
    return {
        "blocks": BLOCKS,
        "main": len(main),
        "safety": len(safe),
        "sha256": digest(rows),
        "output_sha256": digest(outputs),
        "policies": scores,
        "conditional_vs": deltas,
        "event_relation": pairs,
        "main_checks": {
            "aligned_correct": sum(o["checked"] == r["target"] for r, o in main),
            "budget1_deferred": sum(o["budget1"] == "defer" for _, o in main),
            "budget1_wrong_delivered": sum(
                o["budget1"] not in ("defer", r["target"]) for r, o in main
            ),
            "order_flips": sum(
                o["reversed"] != o["predictions"]["conditional"] for _, o in main
            ),
            "replayed": sum(o["replay"] for _, o in main),
        },
    }


def report(detail=None):
    result = {
        "design": "Two closed locations, two shifts, exact totals. 32 blocks × 32 shared templates × both signs per wave. Disjoint names, active then passive. Template reuse precludes independent prose estimates.",
        "truth": "Enumerate concrete totals independent of parsing and assignment search. Identity judgments use separately specified positive-report pairs, including impossible premises. Safety counts a contradiction or inconsistency on a possible affirmative reverse claim as a false exclusion.",
        "verification": "Nine aligned sources per block and eight altered citations per fixed affirmative proposal. The trusted control accepts the original proposal every time. Rejection defers, with separate source-only scores. Constructed corruptions do not estimate decoder prevalence.",
        "waves": {},
    }
    for wave, name in enumerate(("active", "passive")):
        rows = list(panel(wave))
        interventions = list(substitutions(wave))
        if len({(tuple(r["lines"]), r["query"]) for r in rows}) != len(rows):
            raise ValueError("duplicate source/query")
        outputs = [score(r) for r in rows]
        summary = summarize(rows, outputs)
        summary["verification"] = verification(interventions)
        result["waves"][name] = summary
        if detail:
            for row, scores in zip(rows, outputs):
                detail.write(
                    json.dumps(dict(wave=name, **row, **scores), sort_keys=True) + "\n"
                )
    return result


if __name__ == "__main__":
    path = Path(sys.argv[1])
    path.parent.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 2:
        with Path(sys.argv[2]).open("w", encoding="utf-8") as detail:
            summary = report(detail)
    else:
        summary = report()
    path.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
