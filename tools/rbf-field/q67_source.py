"""Synthetic OMN-259 development audit. Source spans only, before vector decoding."""

import json
import re
from collections import Counter

import q65e_source
from q55_frames import FIELDS, ITEMS, NUMBERS, PEOPLE
from q66d_annotations import digest
from q67_prose import panel

RECEIPT = re.compile(
    r"([A-Z][a-z]+) received ([1-9][0-9]?) ([a-z]+) from ([A-Z][a-z]+)\."
)


def supplement(text, spans):
    """Post-hoc, experimental source-only positive receipt. No default changes."""
    if spans:
        return spans
    match = RECEIPT.fullmatch(text)
    if not match:
        return spans
    recipient, count, item, origin = match.groups()
    if (
        {recipient, origin} - set(PEOPLE)
        or origin == recipient
        or int(count) not in NUMBERS
        or item not in ITEMS
    ):
        return spans
    return [
        {
            "span": [0, len(text) - 1],
            "scope": "asserted",
            "frame": {
                "actor": origin,
                "recipient": recipient,
                "verb": "receive",
                "count": int(count),
                "item": item,
                "negative": False,
            },
            "rule": "literal-receipt",
        }
    ]


def infer(model, texts):
    """No instance identifier, scenario, paired observation or gold fields."""
    return [q65e_source.infer(model, text) for text in texts]


def _bag(events, day=False):
    return Counter(
        tuple(e[k] for k in FIELDS) + ((e.get("day"),) if day else ()) for e in events
    )


def evaluate(row, trace):
    """Intersect event multisets document by document. Never count a deferred frame."""
    accepted = [s for s in trace if s["scope"] == "asserted" and s["frame"] is not None]
    outputs = [m["frame"] for m in accepted]
    resolved = row["state"] == "asserted"
    # Both sides of an unresolved conflict are evidence. Neither is a licensed fact.
    targets = row["events"] if resolved else []
    gold, predicted = _bag(targets), _bag(outputs)
    dated_gold, dated_predicted = _bag(targets, True), _bag(outputs, True)
    return {
        "documents": 1,
        "assertable": int(resolved),
        "target_events": len(targets),
        "predicted_events": len(outputs),
        "matches": (gold & predicted).total(),
        "omissions": (gold - predicted).total(),
        "extras": (predicted - gold).total(),
        "assertable_exact": int(resolved and gold == predicted),
        "exact_including_empty": int(gold == predicted),
        "exact_plus_day_assertable": int(resolved and dated_gold == dated_predicted),
        "matches_plus_day": (dated_gold & dated_predicted).total(),
        "qualified_targets": sum(t["day"] is not None for t in targets),
        "time_context_spans": sum(
            m.get("context", {}).get("kind") == "temporal" for m in accepted
        ),
        "explicit_day_outputs": sum(t.get("day") is not None for t in outputs),
        "false_assertion_documents": int(not resolved and bool(outputs)),
        "nonassertable": int(not resolved),
        "silent": int(not trace),
        "only_deferred": int(bool(trace) and all(s["scope"] == "defer" for s in trace)),
    }


def score(rows, traces):
    total = Counter()
    families, states = {}, {}
    for row, trace in zip(rows, traces, strict=True):
        metrics = evaluate(row, trace)
        total.update(metrics)
        family = families.setdefault(row["family"], Counter())
        state = states.setdefault(row["state"], Counter())
        for k in (
            "documents",
            "target_events",
            "matches",
            "omissions",
            "extras",
            "assertable_exact",
            "exact_plus_day_assertable",
            "time_context_spans",
        ):
            family[k] += metrics[k]
        for k in (
            "documents",
            "predicted_events",
            "false_assertion_documents",
            "silent",
            "only_deferred",
        ):
            state[k] += metrics[k]
    return {"total": total, "by_family": families, "by_state": states}


def run():
    rows = panel()
    texts = [r["text"] for r in rows]
    if set(texts).intersection(q65e_source.train_texts()):
        raise ValueError("exact overlap with source training")
    model = q65e_source.fit()
    baseline = infer(model, texts)
    trial = [supplement(t, spans) for t, spans in zip(texts, baseline, strict=True)]
    decisions = {}
    for row, base, alt in zip(rows, baseline, trial, strict=True):
        entry = {"q65e": base}
        if base != alt:
            entry["posthoc"] = alt
        decisions[row["id"]] = entry
    return {
        "purpose": "synthetic source-only development",
        "panel_sha256": digest(rows),
        "model": q65e_source.receipt(model),
        "exact_training_text_overlap": 0,
        "q65e": score(rows, baseline),
        "posthoc": score(rows, trial),
        "changed_documents": sum("posthoc" in d for d in decisions.values()),
        "decisions": decisions,
    }


if __name__ == "__main__":
    # One record per line keeps each trace readable in review.
    value = run()
    entries = value.pop("decisions")
    print(
        json.dumps(value, sort_keys=True, indent=2).rstrip()[:-2]
        + ',\n  "decisions": {'
    )
    print(
        ",\n".join(
            "    " + json.dumps(k) + ": " + json.dumps(v, sort_keys=True)
            for k, v in entries.items()
        )
    )
    print("  }\n}")
