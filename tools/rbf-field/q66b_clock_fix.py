"""Post-exposure Q66b receipt-clock diagnostic. The frozen reader is unchanged.

A conjunction can link two objects of one receipt. Recover a trailing date
only after a restricted nominal continuation or another independent day.
Do not invent a second transfer, speaker, object or time for another clause.
"""

import argparse
import re
from pathlib import Path

import q66_revision as rev
import q66_source as src
import q66b_reader as frozen
from q53_data import load, save
from q66b_metrics import counts
from q66b_panel import ROOT

# Possessives may lack an apostrophe in historical transcription.
CONTINUATION = re.compile(
    r"\s*and\s+(?:(?:your|his|her|their|my|our|the|a|an|[A-ZÀ-Þ][\w’'\-]*(?:['’]?s))\s+)?"
    + rev.OBJECT.pattern
    + r"\s+"
)
NEXT_DAY = re.compile(r"\s*(?:and|or)\s+", re.IGNORECASE)
STOP = re.compile(r"\s*(?:$|[.!?;]|--|—)")


def continuation(text, end):
    """A second coordinated object or day, never a finite second clause."""
    start = CONTINUATION.match(text, end) or NEXT_DAY.match(text, end)
    if not start:
        return []
    pos = start.end()
    dates = []
    while m := src.TIME.match(text, pos):
        dates.append(m)
        if STOP.match(text, m.end()):
            return dates
        sep = NEXT_DAY.match(text, m.end())
        if not sep:
            break
        pos = sep.end()
    return []


def extract(text, *, anchor=None, author=None, recipient=None):
    trace = frozen.extract(text, anchor=anchor, author=author, recipient=recipient)
    if not author:
        return trace
    retained = []
    for e in trace["events"]:
        start, end = e["context"]
        frame = e["frame"]
        dates = (
            continuation(text, end)
            if frame["verb"] in ("receive", "get") and not frame["negative"]
            else []
        )
        if dates:
            # Use an overt event-day cue in preference to discourse recency
            # ('just'). Exclude dates already linked to an object or warrant.
            links = [c for c in e["clocks"] if c["role"] == "event"]
            for m in dates:
                try:
                    day = src.resolve(m[1], anchor)
                except OverflowError:
                    day = src.UNKNOWN
                cue = {
                    "span": list(m.span()),
                    "role": "event",
                    "day": day,
                    "source": "coordinated receipt",
                }
                links.append(cue)
                e["clocks"].append(cue)
            days = {c["day"] for c in links}
            context = [start, dates[-1].end()]
            if len(days) > 1 or (src.UNKNOWN in days and len(links) > 1):
                trace["withheld"].append(
                    {"span": context, "reason": "competing receipt days"}
                )
                continue
            e["context"] = context
            frame["day"] = days.pop()
        retained.append(e)
    trace["events"] = retained
    trace["deferred"] = bool(trace["withheld"] and not retained)
    evidence = [e["frame"] for e in retained]
    for e in retained:
        conflict = src.verdict(evidence, e["frame"]) == "conflict"
        e["status"] = "conflict" if conflict else "asserted"
    return trace


def compare(rows, labels=None):
    summary = {
        "documents": len(rows),
        "registered_matches": 0,
        "diagnostic_matches": 0,
        "gained": 0,
        "lost": 0,
        "changed": [],
    }
    for row in rows:
        key = row["id"]
        meta = {
            "anchor": row.get("anchor", row.get("date")),
            "author": row.get("author"),
            "recipient": row.get("recipient"),
        }
        before, after = (
            src.asserted(frozen.extract(row["text"], **meta)),
            src.asserted(extract(row["text"], **meta)),
        )
        gold = (
            row["facts"]
            if labels is None
            else [f for f in labels[key] if f["status"] == "asserted"]
        )
        m, n = [counts(gold, frames)["matched"] for frames in (before, after)]
        summary["registered_matches"] += m
        summary["diagnostic_matches"] += n
        if before != after:
            summary["changed"].append({"id": key, "before": before, "after": after})
            summary["gained"] += max(0, n - m)
            summary["lost"] += max(0, m - n)
    return summary


def replay():
    result = {
        "status": "Post-exposure diagnostic. Counts refer to seven-field matches within each document, not successful documents."
    }
    old = ROOT.parent / "q66"
    for folder, name, label in (
        (old, "panel", None),
        (old, "challenge", None),
        (old, "natural", "natural-gold"),
        (old, "letters-extra", "letters-gold"),
        (ROOT, "panel", None),
        (ROOT, "prose", "prose-final"),
    ):
        result[folder.name + "/" + name] = compare(
            load(folder / (name + ".json")),
            load(folder / (label + ".json")) if label else None,
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    save(args.out, replay())
