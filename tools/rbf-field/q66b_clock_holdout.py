"""Q66b clock checks on separately authored text. No fitting or corpus sampling.

The broad panel predates inspection of either reader. The receipt stress test
was written after code inspection, with both files fixed before scoring. Each
pair shares a scenario. "Empty" requires withholding all assertions, including
in ambiguous cases. Also record whether the reader marked a deferral.
"""

import argparse
from collections import Counter

import q66_source
import q66b_clock_fix
import q66b_reader
from q53_data import load, save, sha
from q66b_panel import ROOT

PANELS = {
    "clock-holdout": "7672ef5b14b40c5e95c34c7a973f3eca65e4e7e1a2b3745d1faf56769df5fdd0",
    "clock-holdout-receipts": "f28d6fc0014ba141ac5e1b992af50b3f039a02cf16c2d31a35ef673eeff9074a",
}
OUTPUT = ROOT / "clock-holdout-results.json"
KEYS = ("actor", "recipient", "verb", "count", "item", "negative", "day")


def key(f, lemma=False):
    row = dict(f)
    if lemma and row["count"] and row["count"] > 1:
        # Secondary analysis only. Gold uses singular heads per natural.md.
        # The controlled count reader returns the surface plural instead.
        noun = row["item"]
        row["item"] = "box" if noun == "boxes" else noun.removesuffix("s")
    return tuple(row[k] for k in KEYS)


def scores(expected, predicted, deferred):
    gold = Counter(map(key, expected))
    observed = Counter(map(key, predicted))
    basic = Counter(key(x, True) for x in predicted)
    complete = (gold & basic).total()
    six = (
        Counter(key(x)[:-1] for x in expected)
        & Counter(key(x, True)[:-1] for x in predicted)
    ).total()
    return {
        "rows": 1,
        "facts": len(expected),
        "outputs": len(predicted),
        "strict_matches": (observed & gold).total(),
        "strict_documents": int(gold == observed),
        "nonempty_documents": int(bool(gold)),
        "empty_documents": int(not gold),
        "asserted_on_empty": int(not gold and bool(observed)),
        "explicit_deferrals_on_empty": int(not gold and deferred and not observed),
        "lemma_matches": complete,
        "lemma_documents": int(gold == basic),
        "lemma_six_fields": six,
        "wrong_or_missing_day_given_six": six - complete,
        "unsupported_six_fields": len(predicted) - six,
        "unrecovered_six_fields": len(expected) - six,
        "lemma_unknown_matches": sum(
            (basic & gold)[k] for k in gold if k[-1] == "unknown"
        ),
        "unknown_targets": sum(x["day"] == "unknown" for x in expected),
    }


def panel(name):
    src = ROOT / (name + ".json")
    if sha(src) != PANELS[name]:
        raise ValueError("clock labels or text changed")
    rows = load(src)
    results = {}
    totals = {"registered": Counter(), "diagnostic": Counter()}
    delta = Counter({"match_gain": 0, "match_loss": 0, "changed_assertions": 0})
    for r in rows:
        entry = results[r["id"]] = {}
        meta = {k: r[k] for k in ("anchor", "author", "recipient")}
        matches = []
        for arm, reader in (
            ("registered", q66b_reader),
            ("diagnostic", q66b_clock_fix),
        ):
            trace = reader.extract(r["text"], **meta)
            predicted = q66_source.asserted(trace)
            entry[arm] = {"asserted": predicted, "deferred": trace["deferred"]}
            counts = scores(r["expected"], predicted, trace["deferred"])
            totals[arm].update(counts)
            matches.append(counts["strict_matches"])
        gap = matches[1] - matches[0]
        delta.update(
            match_gain=max(gap, 0),
            match_loss=max(-gap, 0),
            changed_assertions=int(
                entry["registered"]["asserted"] != entry["diagnostic"]["asserted"]
            ),
        )
    return {
        "input_sha256": PANELS[name],
        "pairs": len({r["cluster"] for r in rows}),
        "totals": totals,
        "paired": delta,
        "predictions": results,
    }


def replay():
    return {
        "notes": [
            "Blind broad checks and separate reader-informed receipt challenge. Both use matched pairs of authored examples. No population estimate.",
            "The seven-field strict score retains every original mismatch. After scoring we also compared singular heads with plural surface items and separated time errors from missing fields.",
            "In r12a arrival of the packet has no explicit recipient. The target retains only the letter. Both readers also infer delivery of the packet to the author.",
            "r07a and r08a accept two expressions for one calendar day. r06a, r06b, r07b and r08b withhold a single day because interpretations compete or lack an anchor.",
        ],
        **{name: panel(name) for name in PANELS},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = replay()
    if args.check:
        if result != load(OUTPUT):
            raise ValueError("clock holdout scores changed")
    else:
        save(OUTPUT, result)
