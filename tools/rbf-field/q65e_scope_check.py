"""Q65e post-selection sensitivity to dates on negated transfers.

Score the original six fields. A correct projected denial says nothing about
another time. The remainder keeps dated affirmatives, so neither this split
nor a change in its accuracy is a controlled causal test of a date effect.
Only aggregate denominators and counts leave the private replay.
"""

import argparse
import json
from pathlib import Path

from q53_data import load, save
from q55_freeze import digest
from q55b_generate import parse
from q65_recount import FAMILIES, _selected
from q65_run import Q65E
from q65d_guard_audit import inputs

ARMS = ("stock", "nine", "q56", "refit", "q65e")
VIEWS = {"competitive": 512, "clean": 256}
SUBSETS = ("dated_negative", "rest")


def _blank():
    return {
        "n": 0,
        "missing": 0,
        **{a: {"exact": 0, "direction": 0, "sign": 0} for a in ARMS},
    }


def _accumulate(counts, choices, gold):
    counts["n"] += 1
    if choices["stock"] is None:
        counts["missing"] += 1
        return
    for arm in ARMS:
        frame = choices[arm]
        row = counts[arm]
        row["exact"] += int(frame == gold)
        row["direction"] += int(
            all(frame[k] == gold[k] for k in ("actor", "recipient"))
        )
        row["sign"] += int(frame["negative"] == gold["negative"])


def run(kit):
    rows, _, menus, captions, _, picks = inputs(kit, Q65E)
    bank = [parse(text) for text in captions]
    report = {f: {v: {k: _blank() for k in SUBSETS} for v in VIEWS} for f in FAMILIES}
    for row in rows:
        family = row["type"]
        if family not in FAMILIES:
            continue
        if row["view"] not in ("neutral", "cue", "clean"):
            raise ValueError("unknown view")
        view = "clean" if row["view"] == "clean" else "competitive"
        (gold,) = row["facts"]
        text = row["text"]
        dated = (
            " on Saturday." if family == "request" else " on Monday afternoon."
        ) in text
        if dated != (row["form"] == (0 if family == "request" else 1)):
            raise ValueError("date and construction disagree")
        subset = "dated_negative" if dated and gold["negative"] else "rest"
        key = digest(text)
        _, decisions = _selected(menus[key], picks[key], bank, Q65E.arms)
        _accumulate(report[family][view][subset], decisions, gold)
    for family, views in report.items():
        for view, cells in views.items():
            n = VIEWS[view]
            if (
                cells["dated_negative"]["n"] != n // 8
                or cells["rest"]["n"] != 7 * n // 8
            ):
                raise ValueError("incomplete dated-denial split")
    return report


def reconcile(report, results):
    """Check that the disjoint split reconstructs each original total."""
    for family, views in report.items():
        for view, cells in views.items():
            group = family + "_clean" if view == "clean" else family
            for arm in ARMS:
                whole = results["counts"][group]["whole"][arm]
                for key in ("exact", "direction", "sign"):
                    observed = sum(c[arm][key] for c in cells.values())
                    if observed != whole["negative" if key == "sign" else key]:
                        raise ValueError(
                            "scope split does not reproduce registered totals"
                        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    counts = run(args.private)
    public = Q65E.root / "results.json"
    if public.exists():
        reconcile(counts, load(public))
    if args.output:
        save(args.output, counts)
    else:
        print(json.dumps(counts))
