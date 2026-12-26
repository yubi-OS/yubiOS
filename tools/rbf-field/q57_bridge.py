"""Post hoc counterfactual on the sealed 25% acquisition traces.

A query and optional English uniqueness condition are generated from the
focal target. The selected observations supply only the decoded premises.
The condition was never observed, and this is not an event-identification
score. No gold label, event ID or family tag drives report retrieval.
"""

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from q55_frames import PAST
from q55b_generate import parse
from q57_ledger import NOUN, read

STAMP = re.compile(
    r"The (early|late) shift on (Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday) at the (north|south|east|west) office\."
)


def bind(focal, pool):
    """Same purchased shift, office and predicted cluster. Keep self first."""
    if not focal["purchased"] or not focal["stamp"]:
        return []
    unique = {focal["source"]: focal}
    for row in pool:
        if (
            row["purchased"]
            and row["pool"] == focal["pool"]
            and row["stamp"] == focal["stamp"]
            and row["cluster"] == focal["cluster"]
        ):
            unique.setdefault(row["source"], row)
    return list(unique.values())


def clock(stamp):
    match = STAMP.fullmatch(stamp)
    if match is None:
        raise ValueError("unsupported timestamp")
    shift, day, _ = match.groups()
    # Only the label changes. Office and entire stamp matched before rendering.
    return day + " " + {"early": "morning", "late": "afternoon"}[shift]


def sentence(frame, time):
    verb = "did not " + frame["verb"] if frame["negative"] else PAST[frame["verb"]]
    return (
        f"On {time}, {frame['actor']} {verb} exactly {frame['count']} "
        f"{frame['item']} to {frame['recipient']}."
    )


def key(frame):
    return (
        tuple(sorted((frame["actor"], frame["recipient"]))),
        frame["verb"],
        frame["item"],
    )


def predict(group, arm, time, query, intervention):
    """No target data passed here apart from the query and optional rule."""
    frames = [parse(r[arm]) for r in group]
    if None in frames:
        return "defer"
    lines = [sentence(f, time) for f in frames]
    return read(lines + intervention, query)["prediction"]


def evaluate(focal, pool):
    group = bind(focal, pool)
    if not group:
        return None
    time = clock(focal["stamp"])
    target = focal["gold"]
    a, b = target["actor"], target["recipient"]
    query = sentence({**target, "actor": b, "recipient": a, "negative": False}, time)
    cue = (
        f"On {time}, there was at most one {NOUN[target['verb']]} "
        f"of {target['item']} between {a} and {b}."
    )
    # Score against all available reports for this query, independent of the
    # predicted cluster, also when it lost a relevant source.
    reference = sorted(
        {
            sentence(row["gold"], time)
            for row in pool
            if row["purchased"]
            and row["pool"] == focal["pool"]
            and row["stamp"] == focal["stamp"]
            and key(row["gold"]) == key(target)
        }
    )
    result = {}
    for condition, extra in (("free", []), ("conditional", [cue])):
        predictions = {}
        for arm in ("q56", "gain"):
            for size, selected in (("self", [focal]), ("cluster", group)):
                predictions[arm + "_" + size] = predict(
                    selected, arm, time, query, extra
                )
        result[condition] = (read(reference + extra, query)["prediction"], predictions)
    return {"extra": len(group) - 1, "judgments": result}


def tally(cases):
    out = {"reports": len(cases), "with_extra": sum(bool(c["extra"]) for c in cases)}
    if not cases:
        return out
    for condition in ("free", "conditional"):
        rows = [c["judgments"][condition] for c in cases]
        stats = {"target": dict(Counter(y for y, _ in rows))}
        for arm in ("q56", "gain"):
            for size in ("self", "cluster"):
                name = arm + "_" + size
                pairs = [(y, p[name]) for y, p in rows]
                stats[name] = {
                    "correct": sum(y == p for y, p in pairs),
                    "false_exclusions": sum(
                        y in ("unknown", "supported") and p == "contradicted"
                        for y, p in pairs
                    ),
                    "false_conflicts": sum(
                        y != "inconsistent" and p == "inconsistent" for y, p in pairs
                    ),
                    "missed_conflicts": sum(
                        y == "inconsistent" and p != "inconsistent" for y, p in pairs
                    ),
                    "deferred": sum(p == "defer" for _, p in pairs),
                }
                if condition == "conditional":
                    # An ignored license adds no fact in the free model. Keep
                    # the reference world fixed when measuring its value.
                    before = [c["judgments"]["free"][1][name] for c in cases]
                    stats[name].update(
                        correct_ignoring_rule=sum(
                            y == b for (y, _), b in zip(pairs, before, strict=True)
                        ),
                        new_false_exclusions=sum(
                            y in ("unknown", "supported")
                            and p == "contradicted"
                            and b != "contradicted"
                            for (y, p), b in zip(pairs, before, strict=True)
                        ),
                        new_false_conflicts=sum(
                            y != "inconsistent"
                            and p == "inconsistent"
                            and b != "inconsistent"
                            for (y, p), b in zip(pairs, before, strict=True)
                        ),
                    )
                if size == "cluster":
                    stats[name].update(
                        repairs_vs_self=sum(
                            y == p[name] and y != p[arm + "_self"] for y, p in rows
                        ),
                        harms_vs_self=sum(
                            y != p[name] and y == p[arm + "_self"] for y, p in rows
                        ),
                    )
        out[condition] = stats
    return out


def wave(rows):
    pools = defaultdict(list)
    for row in rows:
        pools[row["pool"]].append(row)
    parts = defaultdict(list)
    totals = Counter()
    for row in rows:
        if not row["purchased"]:
            continue
        case = evaluate(row, pools[row["pool"]])
        section = row["family"] if row["family"] in ("dispute", "hidden") else "main"
        totals[section] += 1
        if case is not None:
            parts[section].append(case)
    return {
        s: {"purchased": totals[s], **tally(parts[s])}
        for s in ("main", "dispute", "hidden")
    }


def run(root: Path):
    result = {
        "design": "Post hoc. Reference-generated affirmative reverse query with and without a hypothetical at-most-one rule. Neither clock nor cluster implies exclusivity. Same gain clusters and context purchases in all arms. Self and linked readings scored against all purchased gold premises matching the full stamp and query key. Counts use focal mentions, including dependent repetitions. Missing stamps excluded.",
        "units": "One judgment per eligible focal mention per condition. Extra evidence counts distinct source strings beyond self within the predicted cluster and exact purchased stamp. False exclusions are contradicted calls on unknown or supported queries. False conflicts reported separately. Conditional scores include contrasts with the rule ignored on the same hypothetical target.",
    }
    for name in ("test", "replica"):
        result[name] = wave(json.loads((root / (name + "-trace.json")).read_text()))
    return result


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), separators=(",", ":")))
