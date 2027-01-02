"""OMN-272. Evaluate the frozen calibration and decompose report-level failures."""

import argparse
import json
import re
from collections import Counter
from statistics import fmean

from followup_calibration import (
    GRID,
    ROOT,
    evidence,
    inputs,
    matched,
    reader,
    record,
    require,
    rounded,
    sha,
)

FIT_SHA = "2100f10e02e70ef661d8c08e137eccc977a8c1ac30d0951b5b1989c81a73fc93"


def fact(sender, recipient, item, count=1, verb="sent"):
    return {
        "actor": sender,
        "recipient": recipient,
        "item": item,
        "count": count,
        "verb": verb,
        "negative": False,
    }


def examples(row):
    a, b = row["sender"], row["recipient"]
    targets = [fact(a, b, noun, verb=row["surface"]) for noun in row["items"]]
    yield "excerpt", row["excerpt"], targets
    # One local recipient token in both baseline and lowercase-name probe.
    b = b.split()[-1]
    head = f"{a} sent one book to {b}"
    yield "baseline", head + ".", [fact(a, b, "book")]
    yield "name", f"{a} sent one book to {b.lower()}.", [fact(a, b.lower(), "book")]
    yield "amount", f"{a} sent thirteen books to {b}.", [fact(a, b, "books", 13)]
    yield "modifier", f"{a} quietly sent one book to {b}.", [fact(a, b, "book")]
    yield (
        "events",
        f"{head}; {b} sent two maps to {a}.",
        [fact(a, b, "book"), fact(b, a, "maps", 2)],
    )


def adapt(clause):
    """Assume the controlled stress grammar with a named destination after 'to'."""
    text = re.sub(r"\bthirteen\b", "13", clause)
    text = re.sub(r"\bquietly (?=\w+ed\b|sent\b)", "", text)
    # Reapply the same mapping independently on the re-encoded caption.
    name = re.search(r"\bto ([a-z]+)(?=\.?$| \d+ )", text)
    if not name:
        return text, {}
    surface = name[1]
    if surface in {"her", "him", "them", "it", "me", "us", "you"}:
        return text, {}
    alias = surface.title()
    return text[: name.start(1)] + alias + text[name.end(1) :], {alias: surface}


def original(f, restore):
    return {**f, **{key: restore.get(f[key], f[key]) for key in ("actor", "recipient")}}


def read_clause(model, clause, adapter, table):
    text, restore = adapt(clause) if adapter else (clause, {})
    runs = matched(model, text)
    menu = [original(x["fact"], restore) for x in runs[0]["options"]]
    return {
        "input": clause,
        "normalized": text,
        "options": menu,
        "evidence": evidence(table, runs[0]),
        "index": [x["index"] for x in runs],
        "margin": [rounded(x["margin"]) for x in runs if x["choice"] is not None],
    }


def read_report(model, text, adapter, table):
    """No labels, author identifiers, grouping or input index at prediction time."""
    clauses = [s.strip() for s in text.split(";")] if adapter else [text]
    direct = [read_clause(model, s, adapter, table) for s in clauses]
    captions = []
    for j in range(len(GRID)):
        if any(not d["options"] for d in direct):
            captions.append(None)
            continue
        captions.append(
            "; ".join(
                reader.render(d["normalized"], d["options"][d["index"][j]])
                for d in direct
            )
        )
    back = {}
    for caption in dict.fromkeys(captions):
        if caption is None:
            continue
        rendered = caption.split("; ") if adapter else [caption]
        back[caption] = [read_clause(model, s, adapter, table) for s in rendered]
    return {"direct": direct, "captions": captions, "returns": back}


def selected(readings, j):
    if not readings or any(not d["options"] for d in readings):
        return []
    for clause in readings:
        idx = clause["index"][j]
        require(
            type(idx) is int and 0 <= idx < len(clause["options"]), "invalid selection"
        )
    return [d["options"][d["index"][j]] for d in readings]


def multiset(facts):
    return Counter(tuple(f[k] for k in reader.ORDER) for f in facts)


def reachable(menus, targets):
    # A report needs a one-to-one assignment, even for duplicate targets.
    if len(menus) != len(targets):
        return False
    if not menus:
        return True
    return any(
        f in menus[0] and reachable(menus[1:], targets[:i] + targets[i + 1 :])
        for i, f in enumerate(targets)
    )


def score(trace, targets, j):
    require(bool(targets), "empty gold")
    direct = trace["direct"]
    choices = selected(direct, j)
    returned = selected(trace["returns"].get(trace["captions"][j]), j)
    goal = multiset(targets)
    offered = reachable([c["options"] for c in direct], targets)
    hit = multiset(choices) == goal
    faithful = bool(choices) and multiset(choices) == multiset(returned)
    back = multiset(returned) == goal
    require(not hit or offered, "correct outside menu")
    require(back == ((hit and faithful) or (not hit and back)), "inconsistent return")
    direction = lambda facts: Counter((f["actor"], f["recipient"]) for f in facts)
    return {
        "reports": 1,
        "abstain": int(not choices),
        "unoffered": int(not offered),
        "wrong_slots": int(bool(choices) and not offered),
        "offered": int(offered),
        "selected": int(hit),
        "direction_loss": int(offered and direction(choices) != direction(targets)),
        "faithful": int(faithful),
        "faithful_wrong": int(faithful and not hit),
        "delivered": int(hit and faithful),
        "accidental": int(not hit and back),
        "returned": int(back),
    }


def paired(before, after):
    require(before.keys() == after.keys(), "unmatched comparisons")
    return {
        k: {
            "repairs": sum(before[i][k] < after[i][k] for i in before),
            "harms": sum(before[i][k] > after[i][k] for i in before),
        }
        for k in ("offered", "selected", "delivered")
    }


def total(rows):
    return {k: sum(r[k] for r in rows.values()) for k in next(iter(rows.values()))}


def predict(model, texts):
    table, traces = {}, {}
    for adapter, label in ((False, "original"), (True, "adapter")):
        for (panel, key), text in texts.items():
            if adapter and panel == "excerpt":
                continue
            traces.setdefault(panel, {}).setdefault(label, {})[key] = read_report(
                model, text, adapter, table
            )
    return {"evidence": table, "by_panel": traces}


def recount(choices, labels, choice):
    output = {"frozen_fraction": choice, "panels": {}}
    keys = set()
    for panel, paths in choices["by_panel"].items():
        report = output["panels"][panel] = {}
        baseline = None
        for label in ["original"] + ([] if panel == "excerpt" else ["adapter"]):
            scores = []
            for j in range(len(GRID)):
                scores.append(
                    {
                        key: score(trace, labels[panel, key], j)
                        for key, trace in paths[label].items()
                    }
                )
            keys.update((panel, key) for key in paths[label])
            frozen = scores[GRID.index(choice)]
            report[label] = {
                "occupancy": total(scores[0]),
                "half": total(scores[1]),
                "ridge": total(scores[2]),
                "frozen": total(frozen),
                "vs_occupancy": paired(scores[0], frozen),
            }
            if baseline is not None:
                report[label]["vs_original"] = paired(baseline, frozen)
            else:
                baseline = frozen
    require(keys == set(labels), "incomplete predictions")
    return output


def sensitivity(fit):
    """Retrospective lower envelope in the calibration mix. Never used to refit."""

    def losses(families):
        return [
            fmean(
                loss[j]
                for group in fit["decisions"].values()
                for family, _, _, loss in group
                if family in families
            )
            for j in range(len(GRID))
        ]

    a = losses({"active", "passive"})
    r = losses({"receipt"})

    def cross(i):
        difference = a[i + 1] - a[i]
        return difference / (difference + r[i] - r[i + 1])

    cuts = [cross(0), cross(1)]
    require(
        0 < cuts[0] < cuts[1] < 1 and a[0] < a[1] < a[2] and r[0] > r[1] > r[2],
        "lower envelope changed",
    )
    return {
        "post_score_only": True,
        "grid": GRID,
        "active": rounded(losses({"active"})),
        "passive": rounded(losses({"passive"})),
        "nonreceipt": rounded(a),
        "receipt": rounded(r),
        "switch_shares": rounded(cuts),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="save the first replay")
    parser.add_argument(
        "--sensitivity", action="store_true", help="write post-score diagnostic once"
    )
    args = parser.parse_args()
    data, model = inputs()
    require(sha(ROOT / "fit.json") == FIT_SHA, "calibration must be frozen first")
    fit = json.loads((ROOT / "fit.json").read_text())
    texts, labels = {}, {}
    for source in data["evaluation"]:
        for panel, text, targets in examples(source):
            key = (panel, source["source"].split("/")[-1])
            require(key not in texts, "duplicate report")
            texts[key], labels[key] = text, targets
    development = {row[1] for group in fit["decisions"].values() for row in group}
    require(len(development) == 360, "calibration duplicate")
    require(
        not development.intersection(reader.sha(t)[:16] for t in texts.values()),
        "sentence overlap",
    )
    trace = predict(model, texts)
    record("choices.json", trace, args.record)
    results = recount(trace, labels, fit["choice"])
    record("scores.json", results, args.record)
    record("sensitivity.json", sensitivity(fit), args.sensitivity)
    for name, rows in results["panels"].items():
        for path, table in rows.items():
            print(name, path, table["frozen"], table["vs_occupancy"])


if __name__ == "__main__":
    main()
