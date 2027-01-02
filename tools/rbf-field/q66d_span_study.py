"""Recount OMN-264/265/267 from identical reports and cached dependency evidence."""

import argparse
import hashlib
import json
import time
from collections import Counter, defaultdict
from datetime import date
from statistics import median

import q65e_source
import q66c_scope
import q66c_source_trial as trial
import q66d_span
from q53_data import sha
from q66_grading_audit import compare, key
from q66_source import asserted
from q66b_metrics import FIELDS
from q66d_span_parse import ARCS, CASES, DATA, PANELS, ROOT

RESULT = DATA / "span-results.json"
TRACE = DATA / "span-traces.json"


def save_traces(path, traces):
    """Keep one record per line for legible per-report diffs."""
    groups = []
    for name, cases in sorted(traces.items()):
        lines = [
            f"    {json.dumps(key)}: {json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)}"
            for key, value in sorted(cases.items())
        ]
        groups.append("  " + json.dumps(name) + ": {\n" + ",\n".join(lines) + "\n  }")
    path.write_text("{\n" + ",\n".join(groups) + "\n}\n", encoding="utf-8")


def literal(f):
    """An explicit seven-field text record for the source route only."""
    if set(f) != set(FIELDS):
        raise ValueError("fields")
    if not all(
        isinstance(f[k], str) and f[k].strip()
        for k in ("actor", "recipient", "item", "verb")
    ):
        raise ValueError("role")
    if type(f["negative"]) is not bool:
        raise ValueError("polarity")
    if f["count"] is not None and (type(f["count"]) is not int or f["count"] < 0):
        raise ValueError("quantity")
    if f["day"] not in (None, "unknown") and (
        not isinstance(f["day"], str)
        or date.fromisoformat(f["day"]).isoformat() != f["day"]
    ):
        raise ValueError("day")
    return "SSM/7 " + json.dumps(
        [f[k] for k in FIELDS], separators=(",", ":"), ensure_ascii=False
    )


def receive(line):
    items = json.loads(line.removeprefix("SSM/7 "))
    if not isinstance(items, list):
        raise TypeError("not a sequence")
    frame = dict(zip(FIELDS, items, strict=True))
    if literal(frame) != line:
        raise ValueError("noncanonical record")
    return frame


def compare_roles(gold, frames):
    """One-to-one multiset comparisons within a document. Never pool across reports."""
    result = compare(gold, frames)

    def bag(events, fields):
        indices = [FIELDS.index(k) for k in fields]
        return Counter(
            tuple(v[i] for i in indices) for v in (key(e, True) for e in events)
        )

    def paired(fields):
        return bag(gold, fields), bag(frames, fields)

    roles = ("actor", "recipient")
    allocation = (*roles, "item", "count")
    a, b = paired(roles)
    correct = a & b
    swapped = Counter({(r, l): n for (l, r), n in (b - a).items()})
    g, p = paired(allocation)
    full_gold, full_pred = paired(FIELDS)
    matched = g & p
    gtime, ptime = paired((*allocation, "day"))
    both = gtime & ptime
    result.update(
        predicate_matches=(bag(gold, ["verb"]) & bag(frames, ["verb"])).total(),
        role_matches=correct.total(),
        role_swaps=((a - b) & swapped).total(),
        dropped_allocations=(g - p).total(),
        unsupported_allocations=(p - g).total(),
        duplicate_extras=sum(
            max(n - max(1, full_gold[k]), 0) for k, n in full_pred.items()
        ),
        cardinality_errors=int(len(gold) != len(frames)),
        excess_count=max(0, len(frames) - len(gold)),
        shortfall=max(0, len(gold) - len(frames)),
        allocation_matches=matched.total(),
        joint_count_day_matches=both.total(),
        wrong_attachment=matched.total() - both.total(),
        exact_allocations_and_days=int(gtime == ptime and bool(gold)),
        nonempty=int(bool(gold)),
    )
    return result


def decide(row, arm, reader):
    meta = {
        "anchor": row.get("anchor", row.get("date")),
        "author": row.get("author"),
        "recipient": row.get("recipient"),
    }
    issue = None
    if arm == "q66c" and any(
        isinstance(meta[k], list) for k in ("author", "recipient")
    ):
        issue = "ambiguous header"
    # Q66c contract requires one valid anchor or None. Invalid metadata stays
    # in the denominator as an explicit rejected input. Never repair its value.
    if arm == "q66c" and meta["anchor"] is not None:
        try:
            date.fromisoformat(meta["anchor"])
        except (TypeError, ValueError):
            issue = "invalid or multiple anchors"
    record = (
        trial.predict(row["text"], meta, arm, reader)
        if not issue
        else {
            "state": "rejected",
            "events": [],
            "withheld": [{"reason": issue}],
            "returned": [],
        }
    )
    original = asserted(record)
    returned = record["returned"]
    typed = [receive(literal(f)) for f in original]
    stats = compare_roles(row["facts"], original)
    goal = row.get("target")
    stats.update(
        documents=1,
        invalid_metadata=int(issue is not None),
        defer=int(record["state"] == "defer"),
        silent=int(not original),
        false_assertion_docs=int(bool(stats["extras"])),
        empty_assertion_docs=int(bool(stats["extras_on_empty"])),
        target_states=int(goal is not None),
        state_matches=int(record["state"] == goal),
        strict_reports=int(
            stats["strict"] == len(original) == len(row["facts"])
            and (record["state"] == goal if goal else bool(original))
        ),
        passive_matches=compare(row["facts"], returned)["normalized"],
        passive_outputs=len(returned),
        passive_drift=int(returned != original),
        typed_matches=compare(row["facts"], typed)["normalized"],
        typed_drift=int(typed != original),
    )
    audit = {
        "state": record["state"],
        "asserted": original,
        "passive": returned,
        "differences": {
            k: v
            for k, v in stats.items()
            if v
            and k
            in (
                "misses",
                "extras",
                "day_only",
                "dropped_allocations",
                "unsupported_allocations",
                "role_swaps",
                "inflection_only",
                "passive_drift",
                "wrong_attachment",
                "invalid_metadata",
            )
        },
    }
    if arm in ("span", "cautious"):
        audit.update(events=record["events"], withheld=record["withheld"])
        del audit["asserted"]
    return stats, audit


def summarize(values):
    result = Counter()
    for v in values:
        result.update(v)
    for field in ("strict", "normalized"):
        for metric, denom in (("precision", "outputs"), ("recall", "targets")):
            result[field + "_" + metric] = (
                round(result[field] / result[denom], 6) if result[denom] else None
            )
    return dict(result)


def replay(timing=False, detailed=False, *, traces=None):
    panels = trial.inputs()
    model = q65e_source.fit()
    readers = {
        "q65e": lambda text, **meta: trial.baseline(model, text, **meta),
        "q66c": q66c_scope.extract,
        "span": q66d_span.extract,
        "cautious": q66d_span.cautious,
    }
    if traces is None:
        traces = {}
    scores = {}
    inputs = {
        str(p.relative_to(ROOT)): sha(p)
        for p in [*PANELS.values(), ARCS, ROOT / "q66b/prose-final.json"]
    }
    q66d_span.cache()
    for name, rows in [
        ("letters", panels["letters"]),
        ("lists", panels["fresh"]),
        ("challenge", json.loads(CASES.read_bytes())),
    ]:
        traces[name] = {}
        groups = defaultdict(lambda: defaultdict(list))
        times = defaultdict(list)
        for row in rows:
            if row["id"] in traces[name]:
                raise ValueError("duplicate case")
            traces[name][row["id"]] = {}
            for arm, reader in readers.items():
                if timing:

                    def timed(text, delegate=reader, clock=times[arm], **meta):
                        t = time.perf_counter_ns()
                        res = delegate(text, **meta)
                        clock.append(time.perf_counter_ns() - t)
                        return res

                    reader = timed
                stats, trace = decide(row, arm, reader)
                traces[name][row["id"]][arm] = trace
                groups[name][arm].append(stats)
                if name != "lists":
                    groups[name + "/" + row.get("collection", row.get("family"))][
                        arm
                    ].append(stats)
        scores.update(
            {
                group: {arm: summarize(v) for arm, v in arms.items()}
                for group, arms in groups.items()
            }
        )
        if timing:
            print(
                name,
                "median reader ms",
                {arm: round(median(t) / 1e6, 3) for arm, t in times.items()},
            )
    if not detailed:
        fields = (
            "strict",
            "normalized",
            "outputs",
            "targets",
            "passive_matches",
            "typed_matches",
            "defer",
            "silent",
            "extras",
        )
        return {
            "scores": {
                group: {
                    arm: {k: v.get(k, 0) for k in fields}
                    for arm, v in scores[group].items()
                }
                for group in ("letters", "lists", "challenge")
            }
        }
    return {
        "inputs": inputs,
        "scores": scores,
        "trace_sha256": hashlib.sha256(
            json.dumps(traces, sort_keys=True).encode()
        ).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--timing", action="store_true")
    opts = parser.parse_args()
    traces = {}
    result = replay(opts.timing, traces=traces)
    if opts.write:
        save_traces(TRACE, traces)
        RESULT.write_text(
            json.dumps(
                result, ensure_ascii=False, separators=(",", ":"), sort_keys=True
            )
            + "\n"
        )
    if json.loads(TRACE.read_bytes()) != traces:
        raise ValueError("span trace drift")
    if json.loads(RESULT.read_bytes()) != result:
        raise ValueError("span replay drift")
    for name, arms in result["scores"].items():
        print(
            name,
            {
                a: (
                    s["strict"],
                    s["normalized"],
                    s["outputs"],
                    s["targets"],
                    s["passive_matches"],
                )
                for a, s in arms.items()
            },
        )
