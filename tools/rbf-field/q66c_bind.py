"""Q66c development. Project a positive coordinated transfer onto each object.

Only a single explicit clause can introduce new facts. Preserve every source
offset by masking siblings with spaces. Each projection must independently
bind the same predicate, participants and calendar scope in the Q66b reader.
"""

import argparse
import itertools
import re
from collections import Counter

import q66_source as src
import q66b_reader as base
from q53_data import load, save, sha
from q66b_metrics import ROOT, counts

OLD = ROOT.parent / "q66b"
OUTPUT = ROOT.parent / "q66c" / "binding.json"
OBJECT = re.compile(
    r"\b(?P<n>\d+|(?i:" + "|".join(base.NUM) + r")) +(?P<item>[a-z][a-z-]+)\b"
)
JOIN = re.compile(r"\s*(?:,|,? *(?:and|or|nor)(?: +not)?)\s*", re.IGNORECASE)
UNBOUND = {
    "We",
    "we",
    "us",
    "Them",
    "Someone",
    "Nobody",
    "Somebody",
    "Anyone",
    "Everyone",
    "Either",
    "Neither",
    "One",
    "Each",
    "Both",
    "Whoever",
    "Unknown",
    "Other",
}


def _coordinated(text, objects):
    return any(
        JOIN.fullmatch(text[a.end() : b.start()])
        for a, b in itertools.pairwise(objects)
    )


def _project(text, objects, meta):
    gaps = [text[a.end() : b.start()].strip() for a, b in itertools.pairwise(objects)]
    if not (
        2 <= len(objects) <= 4
        and gaps[-1] in ("and", ", and")
        and all(g == "," for g in gaps[:-1])
    ):
        return []
    if len({m["item"].removesuffix("s") for m in objects}) != len(objects):
        return []
    if (
        base.NEG.search(text)
        or base.PARTIAL.search(text)
        or base.QUOTE.search(text)
        or re.search(r"\b(?:tomorrow|next)\b", text, re.IGNORECASE)
    ):
        return []
    start, stop = objects[0].start(), objects[-1].end()
    events = []
    signature = None
    for m in objects:
        projected = (
            text[:start]
            + " " * (m.start() - start)
            + m[0]
            + " " * (stop - m.end())
            + text[stop:]
        )
        common = src.TIME.sub(base.blank, projected)
        trace = base.extract(projected, **meta)
        if trace["withheld"] or len(trace["events"]) != 1:
            return []
        e = trace["events"][0]
        f, links = e["frame"], e["links"]
        a, b = e["span"]
        if common[:a].strip(" ,") or common[b:].strip(" ."):
            return []
        if e["status"] != "asserted" or f["negative"] or not f["count"]:
            return []
        if links.get("count") != list(m.span("n")) or links.get("item") != list(
            m.span("item")
        ):
            return []
        if any(text[slice(*links[k])] in UNBOUND for k in ("actor", "recipient")):
            return []
        clocks = e["clocks"]
        if len(clocks) > 1 or any(
            c["role"] != "event" or (a < c["span"][0] < b) for c in clocks
        ):
            return []
        current = ([links[k] for k in ("actor", "recipient", "verb")], clocks, f["day"])
        if signature is not None and current != signature:
            return []
        signature = current
        try:
            if base.decode(base.encode(f)) != f:
                return []
        except ValueError:
            return []
        e.update(
            span=[min(start, a), max(stop, b)],
            conjunct=list(m.span()),
            object_group=[start, stop],
        )
        events.append(e)
    return events


def extract(text, *, anchor=None, author=None, recipient=None):
    meta = {"anchor": anchor, "author": author, "recipient": recipient}
    trace = base.extract(text, **meta)
    objects = list(OBJECT.finditer(text))
    if not _coordinated(text, objects):
        return trace
    events = _project(text, objects, meta)
    if events:
        return {"events": events, "withheld": [], "deferred": False, "verified": False}
    # No positive inference from a fragment of an unsafe coordination. Retain
    # independent sentences and existing conflict evidence for review.
    for sentence in re.finditer(r"[^.!?;]+[.!?;]?", text):
        parts = list(OBJECT.finditer(text, *sentence.span()))
        if not _coordinated(text, parts):
            continue
        for event in trace["events"]:
            if (
                sentence.start() <= event["span"][0] < sentence.end()
                and event["status"] == "asserted"
            ):
                event["status"] = "withheld"
        trace["withheld"].append(
            {"span": list(sentence.span()), "reason": "unresolved coordination"}
        )
    trace["deferred"] = bool(trace["withheld"] and not src.asserted(trace))
    return trace


def evaluate(stem):
    rows = load(OLD / (stem + ".json"))
    labels = load(OLD / "prose-final.json") if stem == "prose" else None
    results = {k: Counter() for k in ("q66b", "projection")}
    changes = Counter()
    for row in rows:
        gold = (
            [e for e in labels[row["id"]] if e["status"] == "asserted"]
            if labels is not None
            else row["facts"]
        )
        args = {
            "anchor": row.get("anchor", row.get("date")),
            "author": row.get("author"),
            "recipient": row.get("recipient"),
        }
        matches = []
        for key, reader in (("q66b", base.extract), ("projection", extract)):
            trace = reader(row["text"], **args)
            frames = src.asserted(trace)
            delivered = [base.decode(base.encode(f)) for f in frames]
            if frames != delivered:
                raise ValueError("literal delivery drift")
            stat = counts(gold, delivered)
            exact = bool(gold and stat["exact"] and not trace["deferred"])
            matches.append(exact)
            results[key].update(
                documents=1,
                nonempty=int(bool(gold)),
                exact_nonempty=int(exact),
                facts=len(gold),
                emitted=len(frames),
                matched=stat["matched"],
                extras=stat["extras"],
                empty_emitted=stat["false_empty"],
                deferred=int(trace["deferred"]),
            )
        before, after = matches
        changes.update(
            repairs=int(after and not before), losses=int(before and not after)
        )
    return {**results, **changes}


def replay():
    return {
        "use": "exposed development only",
        "inputs": {
            f: sha(OLD / f) for f in ("panel.json", "prose.json", "prose-final.json")
        },
        "controlled": evaluate("panel"),
        "letters": evaluate("prose"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = replay()
    if args.check:
        if result != load(OUTPUT):
            raise ValueError("Q66c binding replay mismatch")
    else:
        save(OUTPUT, result)
