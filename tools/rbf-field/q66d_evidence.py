"""OMN-258/266. Distinguish explicit absence, unobserved evidence and signed facts.

Replay never treats a parser annotation as an independent source of truth.
Only controlled English can license a scoped Q58 exclusion.
"""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict

import q65e_source
import q66_revision
import q66b_reader
import q66c_scope
import q66c_source_trial as trial
import q66d_evidence_joint as solver
import q66d_span
import q66d_span_study as span_delivery
from q53_data import load, save, sha
from q55_frames import ITEMS, PAST, PEOPLE
from q66b_metrics import FIELDS, counts

ROOT = trial.TRIAL.parents[1] / "q66d"
RESULT = ROOT / "evidence.json"
TRACE = ROOT / "evidence-traces.json"
ABSENCE = re.compile(
    r"(?:No transfer occurred|There were no transfers) between ([A-Z][a-z]+) and ([A-Z][a-z]+)\."
)
STATUS = {
    "absence": "No transfer occurred between the named parties.",
    "defer": "Transfer evidence is unresolved.",
    "silent": "No reading was supplied.",
    "conflict": "The readings conflict.",
    "asserted": "The following transfers or denials were reported.",
}


class Literal:
    """Use the independent SSM/7 receiver in place of the passive grammar."""

    encode = staticmethod(span_delivery.literal)
    decode = staticmethod(span_delivery.receive)


def panel():
    """Eight dyads, identical participant, item, amount and predicate within contrast."""
    rows = []
    for i in range(8):
        a, b = PEOPLE[2 * i : 2 * i + 2]
        v = list(PAST)[i % len(PAST)]
        item = ITEMS[i]
        fact = {
            "actor": a,
            "recipient": b,
            "verb": v,
            "item": item,
            "count": i + 2,
            "negative": False,
            "day": None,
        }
        other = {
            "actor": b,
            "recipient": a,
            "verb": v,
            "item": ITEMS[i + 1],
            "count": i + 3,
            "negative": True,
            "day": None,
        }
        obj = f"{i + 2} {item} to {b}"
        claim = f"{a} {PAST[v]} {obj}"
        neg = f"{a} did not {v} {obj}"
        reverse = f"{b} did not {v} {i + 3} {ITEMS[i + 1]} to {a}"
        empty = (
            "No transfer occurred" if i % 2 else "There were no transfers"
        ) + f" between {a} and {b}."
        for kind, text, goal, facts in [
            ("absence", empty, "absence", []),
            ("confirmed", claim + ".", "asserted", [fact]),
            ("denied", neg + ".", "asserted", [dict(fact, negative=True)]),
            ("proposal", f"{a} plans to {v} {obj}.", "defer", []),
            ("question", f"Did {a} {v} {obj}?", "defer", []),
            ("missing", f"The log for {a} and {b} is unavailable.", "defer", []),
            (
                "uncertain_absence",
                f"It is unclear whether no transfer occurred between {a} and {b}.",
                "defer",
                [],
            ),
            ("mixed", f"{claim}, but {reverse}.", "asserted", [fact, other]),
            ("mixed_proposal", f"{reverse}. {a} might {v} {obj}.", "asserted", [other]),
            ("reported", f'The draft says, "{empty}"', "defer", []),
        ]:
            rows.append(
                {
                    "id": f"{kind}-{i}",
                    "text": text,
                    "kind": kind,
                    "target": goal,
                    "facts": facts,
                }
            )
    return rows


def extract(text, *, reader=q66c_scope.extract, **meta):
    """Narrow whole-report absence; unsupported silence always defers."""
    match = ABSENCE.fullmatch(text)
    if match and match[1] != match[2]:
        return {
            "verified": False,
            "events": [],
            "withheld": [],
            "absence": list(match.groups()),
            "deferred": False,
        }
    trace = reader(text, **meta)
    return dict(trace, deferred=not trace["events"])


def state(trace):
    if trace["verified"] or any(e["verified"] for e in trace["events"]):
        raise ValueError("self verification")
    if trace.get("absence"):
        if trace["events"] or trace.get("deferred") or trace.get("withheld"):
            raise ValueError("incompatible absence")
        return "absence"
    s = trial.pilot.state(trace)
    return "silent" if s == "empty" else s


def send(trace, codec=q66b_reader):
    """A status sentence plus independently decodable passive captions and citations."""
    label = state(trace)
    payload = []
    for e in trace["events"]:
        if e["status"] == "asserted":
            payload.append([e["span"], codec.encode(e["frame"])])
    return json.dumps(
        [STATUS[label], trace.get("absence"), payload], ensure_ascii=False
    )


def receive(message, codec=q66b_reader):
    sentence, parties, rows = json.loads(message)
    label = {text: k for k, text in STATUS.items()}.get(sentence)
    if label is None:
        raise ValueError("unknown outcome")
    if (label == "absence") != (parties is not None) or (
        parties is not None
        and (
            not isinstance(parties, list)
            or len(parties) != 2
            or parties[0] == parties[1]
            or any(
                not isinstance(p, str) or not re.fullmatch("[A-Z][a-z]+", p)
                for p in parties
            )
        )
    ):
        raise ValueError("absence lacks a pair")
    if label != "conflict" and bool(rows) != (label == "asserted"):
        raise ValueError("invalid event payload")
    return label, parties, [(span, codec.decode(text)) for span, text in rows]


def delivered(trace, codec=q66b_reader):
    label = state(trace)
    events = [
        (e["span"], e["frame"]) for e in trace["events"] if e["status"] == "asserted"
    ]
    try:
        after, parties, back = receive(send(trace, codec), codec)
    except ValueError:
        return "defer", [], False
    same = label == after and trace.get("absence") == parties and events == back
    return (after, back, True) if same else ("defer", [], False)


def _bindings(gold, events):
    """Historical gold has a predicate span. Require overlap and all seven fields."""
    edges = [
        [
            i
            for i, (span, f) in enumerate(events)
            if max(span[0], g["span"][0]) < min(span[1], g["span"][1])
            and counts([g], [f])["exact"]
        ]
        for g in gold
    ]
    taken = {}

    def assign(i, seen):
        for j in edges[i]:
            if j not in seen:
                seen.add(j)
                if j not in taken or assign(taken[j], seen):
                    taken[j] = i
                    return True
        return False

    return sum(assign(i, set()) for i in range(len(gold)))


def score(row, trace, codec=q66b_reader):
    before = state(trace)
    extracted = [
        (e["span"], e["frame"]) for e in trace["events"] if e["status"] == "asserted"
    ]
    after, returned, same = delivered(trace, codec)
    _, tagged, tagged_same = delivered(trace, Literal)
    gold = row["facts"]
    if any(not 0 <= s[0] < s[1] <= len(row["text"]) for s, _ in extracted):
        raise ValueError("invalid source citation")
    target = row.get("target")
    pre = counts(gold, [f for _, f in extracted])
    post = counts(gold, [f for _, f in returned])
    result = Counter(
        n=1,
        gold=len(gold),
        extracted=pre["proposals"],
        matched=pre["matched"],
        delivered_matches=post["matched"],
        false_assertions=post["extras"],
        wrong_deferrals=int(after == "defer" and target in {"asserted", "absence"}),
        silent=int(after == "silent"),
        partial=int(0 < post["matched"] < len(gold)),
        exact_events=post["exact"],
        return_failures=int(not same),
        polarity_only=post["loss_sign"],
        literal_failures=int(not tagged_same),
        literal_matches=counts(gold, [f for _, f in tagged])["matched"],
    )
    if target is not None:
        if target == "empty":
            # Archive convention, a no-event target credited even for silence.
            result["legacy_empty"] = int(after == "silent")
            result["legacy_exact"] = int(same and after == "silent" and post["exact"])
        else:
            result["legacy_exact"] = int(same and after == target and post["exact"])
        result.update(
            exact=int(same and after == target and post["exact"]),
            false_absence=int(after == "absence" and target != "absence"),
            unknown_to_absence=int(
                before in {"silent", "defer"} and after == "absence"
            ),
        )
    else:
        # An archival span is not a scoped ledger. Check full input rather than
        # inventing a site, closed-world inventory or uniqueness premise.
        if solver.SourceIndex(row["text"].splitlines()).error is None:
            raise ValueError("unexpected ledger letter")
        anchored = _bindings(gold, extracted)
        received = _bindings(gold, returned)
        result.update(
            bound=anchored,
            extraction_loss=len(gold) - anchored,
            constraint_withheld=anchored,
            certified=0,
            delivery_loss=anchored - received,
            literal_loss=anchored - _bindings(gold, tagged),
        )
    return result, after


def run(*, traces=None):
    model = q65e_source.fit()
    readers = {
        "q65e": lambda text, **meta: trial.baseline(model, text, **meta),
        "q66b": q66b_reader.extract,
        "q66c": q66c_scope.extract,
        "evidence": extract,
        "span": q66d_span.extract,
        "span_absence": lambda text, **meta: extract(
            text, reader=q66d_span.extract, **meta
        ),
    }
    archive = trial.inputs()
    path = ROOT / "evidence-panel.json"
    rows = load(path)
    if rows != panel():
        raise ValueError("matched contrasts changed")
    solved = solver.experiment()
    if traces is not None:
        traces["joint"] = solved
    out = {
        "schema": 2,
        "panel": sha(path),
        "arcs": sha(ROOT / "span-arcs.json"),
        "field_order": list(FIELDS),
        "joint": {
            "sha256": hashlib.sha256(
                json.dumps(solved, sort_keys=True).encode()
            ).hexdigest(),
            "Q59": [
                {k: item[k] for k in ("deck", "prediction")} for item in solved["Q59"]
            ],
            "four": {k: len(v["joint"]) for k, v in solved["four"].items()},
            "outcomes": {k: v["prediction"] for k, v in solved["outcomes"].items()},
        },
        "inputs": trial.INPUTS,
    }
    for name, documents in [
        ("matched", rows),
        ("letters", archive["letters"]),
        ("archive", archive["fresh"]),
    ]:
        groups = defaultdict(lambda: defaultdict(Counter))
        outcomes = {}
        for row in documents:
            meta = {
                "anchor": row.get("anchor", row.get("date")),
                "author": row.get("author"),
                "recipient": row.get("recipient"),
            }
            outcomes[row["id"]] = {}
            for arm, reader in readers.items():
                trace = reader(row["text"], **meta)
                codec = q66_revision if arm == "q65e" else q66b_reader
                result, label = score(row, trace, codec)
                for group in (
                    "total",
                    row.get("kind", row.get("collection", row.get("target"))),
                ):
                    groups[group][arm].update(result)
                outcomes[row["id"]][arm] = [
                    label,
                    trace.get("absence"),
                    [
                        [e["span"], [e["frame"][k] for k in FIELDS]]
                        for e in trace["events"]
                        if e["status"] == "asserted"
                    ],
                ]
        if traces is not None:
            traces[name] = outcomes
        out[name] = {
            "groups": groups,
            "outcomes_sha256": hashlib.sha256(
                json.dumps(outcomes, sort_keys=True).encode()
            ).hexdigest(),
        }
    return out


if __name__ == "__main__":
    command = argparse.ArgumentParser()
    command.add_argument("--write", action="store_true")
    args = command.parse_args()
    traces = {}
    result = run(traces=traces)
    if args.write:
        span_delivery.save_traces(TRACE, traces)
        save(RESULT, result)
    if load(TRACE) != traces:
        raise SystemExit("evidence trace changed")
    if load(RESULT) != result:
        raise SystemExit("evidence replay changed")
    for name in ("matched", "archive", "letters"):
        print(name, result[name]["groups"]["total"])
