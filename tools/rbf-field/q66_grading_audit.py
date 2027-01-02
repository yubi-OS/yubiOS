"""Offline, post-hoc item-number audit. No prediction receives a corrected field."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from q66b_metrics import FIELDS, total

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
RESULT = ROOT / "q66c/grading.json"

# Closed list of whole-word inflections. Never strip an arbitrary trailing s.
HEADS = {
    "books": "book",
    "boxes": "box",
    "cards": "card",
    "crates": "crate",
    "files": "file",
    "maps": "map",
    "packages": "package",
    "parcels": "parcel",
    "tickets": "ticket",
}


def key(event, normalize):
    if event.get("status", "asserted") != "asserted":
        raise ValueError("expected asserted events only")
    count = event["count"]
    if isinstance(count, bool) or not isinstance(event["negative"], bool):
        raise TypeError("invalid count or polarity")
    if normalize and type(count) is int and count > 1:
        event = dict(event, item=HEADS.get(event["item"], event["item"]))
    return tuple(event[field] for field in FIELDS)


def compare(gold, emitted):
    def matches(normalize, omit_day=False):
        def bag(events):
            keys = (key(e, normalize) for e in events)
            return Counter(k[:-1] if omit_day else k for k in keys)

        return (bag(gold) & bag(emitted)).total()

    strict = matches(False)
    accepted = matches(True)
    six = matches(True, omit_day=True)
    return {
        "targets": len(gold),
        "outputs": len(emitted),
        "strict": strict,
        "normalized": accepted,
        "inflection_only": accepted - strict,
        "misses": len(gold) - accepted,
        "extras": len(emitted) - accepted,
        "day_only": six - accepted,
        "unmatched_even_without_day": len(gold) - six,
        "targets_without_output": len(gold) if not emitted else 0,
        "extras_on_empty": len(emitted) if not gold else 0,
    }


def summarize(gold, predictions):
    if not gold or gold.keys() != predictions.keys():
        raise ValueError("panel ID mismatch")
    stats = Counter()
    details = {}
    for doc, expected in gold.items():
        row = compare(expected, predictions[doc])
        stats.update(row)
        if row["inflection_only"] or row["misses"] or row["extras"]:
            details[doc] = {k: v for k, v in row.items() if v}
    return {"documents": len(gold), **stats, "differences": details}


def asserted(labels):
    return {
        k: [e for e in events if e["status"] == "asserted"]
        for k, events in labels.items()
    }


def replay():
    inputs = {}
    scores = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    clocks = read("q66b/clock-holdout-results.json")
    for panel in ("clock-holdout", "clock-holdout-receipts"):
        rows = read(f"q66b/{panel}.json")
        gold = {r["id"]: r["expected"] for r in rows}
        if len(gold) != len(rows):
            raise ValueError("duplicate clock ID")
        ref = clocks[panel]
        for arm in ("registered", "diagnostic"):
            pred = {k: v[arm]["asserted"] for k, v in ref["predictions"].items()}
            result = summarize(gold, pred)
            old = ref["totals"][arm]
            if (result["strict"], result["normalized"]) != (
                old["strict_matches"],
                old["lemma_matches"],
            ):
                raise ValueError("clock recount diverged")
            scores[f"{panel}/{arm}"] = result

    picks = read("q66/followup-picks.json")
    for panel in ("natural", "letters"):
        gold = asserted(read(f"q66/{panel}-gold.json"))
        for arm in ("original", "revision"):
            pred = {doc: picks[doc][arm]["frames"] for doc in gold}
            scores[f"q66/{panel}/{arm}"] = summarize(gold, pred)

    gold = asserted(read("q66b/prose-final.json"))
    stored = read("q66b/prose-results.json")
    if tuple(stored["fields"]) != FIELDS:
        raise ValueError("unexpected frame layout")
    pred = {}
    for doc, choices in stored["decisions"].items():
        frames = choices["q66b"][1]
        back = stored["returned_nonempty_inputs"].get(doc, {}).get("q66b", [])
        if frames != back:
            raise ValueError("source and returned frames differ")
        pred[doc] = [dict(zip(FIELDS, fields, strict=True)) for fields in back]
    scores["q66b/prose"] = summarize(gold, pred)

    # Q66c archives aggregate correspondence scores only. Rerun that fixed
    # reader from the documents and public metadata before using the labels.
    import q66c_scope
    from q66c_source_trial import measure, predict

    rows = read("q66b/prose.json")
    archive = read("q66c/trial/source-results.json")["letters"]["groups"]["all"][
        "scope"
    ]
    readings = {}
    for row in rows:
        meta = {
            "anchor": row["date"],
            "author": row["author"],
            "recipient": row["recipient"],
        }
        readings[row["id"]] = predict(row["text"], meta, "scope", q66c_scope.extract)
    if len(readings) != len(rows):
        raise ValueError("duplicate letter ID")

    if total(measure({"facts": gold[k]}, p) for k, p in readings.items()) != archive:
        raise ValueError("Q66c letter replay differs from recorded results")
    returned = {k: v["returned"] for k, v in readings.items()}
    if returned != pred:
        raise ValueError("Q66c and Q66b correspondence deliveries diverged")
    scores["q66c/prose"] = summarize(gold, returned)
    return {"inputs": inputs, "item_pairs": HEADS, "scores": scores}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = replay()
    if args.write:
        RESULT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if result != json.loads(RESULT.read_bytes()):
        raise ValueError("grading audit changed")
    for name, row in result["scores"].items():
        print(name, {k: v for k, v in row.items() if k != "differences"})
