"""Controlled source tests generated independently of decoded frame predictions.

Each block varies scope and report history with the same participants and query.
Only the rendered reports and query go to the reader. A separate finite-world
oracle works from the scenario specification, never from the parsed text.
"""

import hashlib
import itertools
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q55_frames import ITEMS, PAST, PEOPLE
from q57_ledger import NOUN, PART, read

SEED = 57120
POLICIES = ("free", "global", "conditional", "oracle")
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
SHIFTS = ("morning", "afternoon", "morning or afternoon")
NEGATIVE = {
    "supported": "contradicted",
    "contradicted": "supported",
    "unknown": "unknown",
    "inconsistent": "inconsistent",
}


def truth(facts, limits, query):
    """Enumerate two shifts times two directions. An unknown shift can be either.

    Zero, every explicit literal, and one other positive value suffice because
    only equality to literals and positivity can distinguish counts.
    """
    literals = {0, query[2]} | {f[2] for f in facts}
    possible = set()
    for world in itertools.product(sorted(literals | {max(literals) + 1}), repeat=4):
        if any(world[2 * i] and world[2 * i + 1] for i in limits):
            continue
        if not all(
            any((world[2 * i + d] == n) != neg for i in ((0, 1) if s == 2 else (s,)))
            for s, d, n, neg in facts
        ):
            continue
        s, d, n, neg = query
        possible.add((world[2 * s + d] == n) != neg)
        if len(possible) == 2:
            return "unknown"
    if not possible:
        return "inconsistent"
    return "supported" if True in possible else "contradicted"


def wording(spec, wave, fact):
    a, b, verb, item, _, day = spec
    s, d, n, neg = fact
    if d:
        a, b = b, a
    when = f"{day} {SHIFTS[s]}"
    if wave == 0:
        action = "did not " + verb if neg else PAST[verb]
        return f"On {when}, {a} {action} exactly {n} {item} to {b}."
    action = PART[verb]
    prefix = "It is false that exactly" if neg else "Exactly"
    return f"{prefix} {n} {item} were {action} to {b} by {a} on {when}."


def restriction(spec, wave, limit, s):
    a, b, verb, item, _, day = spec
    when = f"{day} {SHIFTS[s]}"
    noun = NOUN[verb]
    if wave == 0:
        if limit:
            return f"On {when}, there was at most one {noun} of {item} between {a} and {b}."
        return f"On {when}, more than one {noun} of {item} between {a} and {b} was possible."
    prefix, action = (
        ("No more than one", "occurred") if limit else ("More than one", "was possible")
    )
    return f"{prefix} {noun} of {item} between {b} and {a} {action} on {when}."


def scenarios(n, idx):
    f, r, t = (0, 0, n, False), (0, 1, n, False), (1, 1, n, False)
    # Shared counterfactual block. Changing only one scope statement should
    # switch the first two affirmative judgments between contradicted and unknown.
    yield "unique", [f, f], [0], r, "contradicted"
    yield "open", [f, f], [], r, "unknown"
    yield "reciprocal", [f, r], [], r, "supported"
    yield "return", [f, t], [0, 1], t, "supported"
    yield "conflict", [f, r], [0], r, "inconsistent"
    # Alternating an exact denial and a true zero keeps the reverse open.
    yield (
        "no_positive",
        [(0, 0, n, True) if idx % 2 else (0, 0, 0, False)],
        [0],
        r,
        "unknown",
    )
    yield "ambiguous", [(2, 0, n, False)], [0, 1], r, "unknown"
    # A second occurrence in the original direction, but with a different total.
    yield "repeat", [f, (1, 0, n + 1, False)], [0, 1], (1, 0, n + 1, False), "supported"


def negatives(n):
    f, r, t = (0, 0, n, False), (0, 1, n, False), (1, 1, n, False)
    return [
        ("unrestricted", [f], [], r, "unknown"),
        ("other_shift", [f], [0], t, "unknown"),
        ("valid_return", [f, t], [0, 1], t, "supported"),
        ("valid_reciprocal", [f, r], [], r, "supported"),
        ("uncertain_time", [(2, 0, n, False)], [0, 1], r, "unknown"),
        ("wrong_window", [f], [1], r, "unknown"),
    ]


def blocks(wave):
    rng = random.Random(SEED + wave)
    # Distinct underlying combinations across both waves. Cross-voice controls
    # also vary the participants, so wave differences do not estimate voice.
    names = list(itertools.combinations(PEOPLE, 2))
    random.Random(SEED).shuffle(names)
    names = names[wave::2]
    for i in range(40):
        a, b = names[i]
        if rng.randrange(2):
            a, b = b, a
        yield (
            a,
            b,
            rng.choice(tuple(PAST)),
            rng.choice(ITEMS),
            rng.randrange(2, 12),
            rng.choice(DAYS),
        )
    used = set()
    while len(used) < 300:
        a, b = rng.choice(names)
        if rng.randrange(2):
            a, b = b, a
        spec = (
            a,
            b,
            rng.choice(tuple(PAST)),
            rng.choice(ITEMS),
            rng.randrange(12, 100),
            rng.choice(DAYS),
        )
        if spec not in used:
            used.add(spec)
            yield spec


def records(wave):
    for i, spec in enumerate(blocks(wave)):
        n = spec[4]
        safety = i >= 40
        rows = [negatives(n)[i % 6]] if safety else scenarios(n, i)
        for family, facts, limits, q, expected in rows:
            report = [wording(spec, wave, f) for f in facts]
            context = [restriction(spec, wave, s in limits, s) for s in (0, 1)]
            source = report + context if wave else context + report
            for denied in (False,) if safety else (False, True):
                query = (*q[:3], denied)
                claim = wording(spec, wave, query)
                target = NEGATIVE[expected] if denied else expected
                oracle = truth(facts, limits, query)
                if target != oracle:
                    raise AssertionError((family, target, oracle))
                calls = {p: read(source, claim, p) for p in POLICIES if p != "oracle"}
                predictions = {k: v["prediction"] for k, v in calls.items()} | {
                    "oracle": oracle
                }
                yield {
                    "block": i,
                    "family": family,
                    "safety": safety,
                    "negative": denied,
                    "source": source,
                    "claim": claim,
                    "expected": target,
                    "predictions": predictions,
                    "trace": calls["conditional"],
                }


def bootstrap(after, before):
    # Separate draws by whole counterfactual block, holding both signs together.
    delta = after - before
    byblock = delta.reshape(40, 16).mean(1)
    rng = np.random.default_rng(SEED)
    draws = byblock[rng.integers(40, size=(10000, 40))].mean(1)
    return {
        "repairs": int((delta > 0).sum()),
        "harms": int((delta < 0).sum()),
        "delta": float(delta.mean()),
        "interval": np.quantile(draws, [0.025, 0.975]).tolist(),
    }


def summarize(rows):
    main = [r for r in rows if not r["safety"]]
    safe = [r for r in rows if r["safety"]]
    if len({(tuple(r["source"]), r["claim"]) for r in rows}) != len(rows):
        raise ValueError("duplicate case")
    ok = {
        p: np.array([int(r["predictions"][p] == r["expected"]) for r in main])
        for p in POLICIES
    }
    report = {}
    for p in POLICIES:
        confusion = defaultdict(Counter)
        outcomes = defaultdict(Counter)
        for r in main:
            confusion[r["expected"]][r["predictions"][p]] += 1
        for r in safe:
            outcomes[r["family"]][r["predictions"][p]] += 1
        report[p] = {
            "correct": int(ok[p].sum()),
            "confusion": confusion,
            "matched_unknown_contradiction": int(
                ok[p].reshape(40, 16)[:, [0, 2]].all(1).sum()
            ),
            "both_signs": int(ok[p].reshape(-1, 2).all(1).sum()),
            "correct_by_family": dict(
                Counter(
                    r["family"] for r in main if r["expected"] == r["predictions"][p]
                )
            ),
            "true_reverse_exclusions": sum(
                r["family"] == "unique"
                and not r["negative"]
                and r["predictions"][p] == "contradicted"
                for r in main
            ),
            "recovered_conflicts": confusion["inconsistent"]["inconsistent"],
            "safety": {
                "correct": sum(r["predictions"][p] == r["expected"] for r in safe),
                "false_exclusions": sum(
                    r["predictions"][p] in ("contradicted", "inconsistent")
                    for r in safe
                ),
                "by_family": outcomes,
            },
        }
    raw = json.dumps(rows, sort_keys=True).encode()
    return {
        "scenarios": len(main) // 2,
        "queries": len(main),
        "blocks": 40,
        "safety_queries": len(safe),
        "case_sha256": hashlib.sha256(raw).hexdigest(),
        "policies": report,
        "conditional_vs_free": bootstrap(ok["conditional"], ok["free"]),
    }


def unsupported(wave):
    """Stress the boundary of the frozen grammar with an equivalent quantifier."""
    rows = Counter()
    for spec in itertools.islice(blocks(wave), 40):
        a, b, verb, item, n, day = spec
        rule = f"Fewer than two {NOUN[verb]}s of {item} between {a} and {b} occurred on {day} morning."
        fact = wording(spec, wave, (0, 0, n, False))
        query = wording(spec, wave, (0, 1, n, False))
        rows[read([rule, fact], query)["prediction"]] += 1
    return {"expected": "contradicted", "outcomes": rows, "n": 40}


def report(detail=None):
    result = {
        "design": "Two controlled wording panels. Clock, verb, item, people and at-most-one evidence parsed from complete sentences. Each panel uses 40 blocks of eight variants with two queries per variant, plus 300 separate safety cases. Shared grammar limits generalization.",
        "resampling": "10000 paired draws over entire 16-judgment blocks, seed 57120. Frozen templates are not independent samples of open prose.",
        "waves": {},
        "examples": [],
    }
    for wave, name in enumerate(("active", "passive")):
        rows = list(records(wave))
        result["waves"][name] = summarize(rows)
        result["waves"][name]["outside_grammar"] = unsupported(wave)
        if detail is not None:
            for row in rows:
                detail.write(
                    json.dumps({"wave": name, **row}, separators=(",", ":")) + "\n"
                )
        for i in (0, 2, 6, 8, 12) if wave == 0 else (1, 4, 10, 14, 640):
            result["examples"].append(rows[i])
    return result


if __name__ == "__main__":
    path = Path(sys.argv[1])
    path.parent.mkdir(exist_ok=True, parents=True)
    if len(sys.argv) > 2:
        with Path(sys.argv[2]).open("w") as detail:
            summary = report(detail)
    else:
        summary = report()
    path.write_text(json.dumps(summary, separators=(",", ":")) + "\n")
