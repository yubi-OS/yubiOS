"""Compare the post-trial revision and frozen source rule. No promotion gate."""

import argparse
from collections import defaultdict
from pathlib import Path

import q66_revision as update
import q66_source as frozen
from q53_data import load, save
from q66_evaluate import ROOT, counts, total


def run(work):
    predictions = {}
    groups = defaultdict(lambda: defaultdict(list))
    for stem, label in (
        ("panel", "controlled_dev"),
        ("challenge", "challenge"),
        ("natural", "letters_dev"),
        ("letters-extra", "extra"),
    ):
        letters = stem in {"natural", "letters-extra"}
        if letters:
            targets = load(
                ROOT
                / ("natural-gold.json" if stem == "natural" else "letters-gold.json")
            )
        for r in load(ROOT / f"{stem}.json"):
            key = r["id"]
            if key in predictions:
                raise ValueError("duplicate key across panels")
            saved = {}
            for arm, reader in (("original", frozen), ("revision", update)):
                trace = reader.extract(
                    r["text"],
                    anchor=r.get("anchor", r.get("date")),
                    author=r.get("author"),
                    recipient=r.get("recipient"),
                )
                raw = frozen.asserted(trace)
                if arm == "original":
                    rendered = [frozen.render(f) for f in raw]
                    frames = list(map(frozen.parse_return, rendered))
                else:
                    rendered = [update.encode(f) for f in raw]
                    frames = list(map(update.decode, rendered))
                if frames != raw or trace["verified"]:
                    raise ValueError("textual return drift on " + key)
                saved[arm] = {"sentences": rendered, "frames": frames}
            predictions[key] = saved
            goal = (
                [e for e in targets[key] if e["status"] == "asserted"]
                if letters
                else r["facts"]
            )
            tags = [label, label + "_" + (r["collection"] if letters else r["family"])]
            if not goal:
                tags.append(label + "_empty")
            elif not letters:
                tags.append(
                    label
                    + ("_denied" if any(f["negative"] for f in goal) else "_positive")
                )
            for arm, data in saved.items():
                frames = data["frames"]
                stats = counts(goal, frames)
                stats["opposite_sign"] = sum(
                    any(
                        frozen.core(g) == frozen.core(f)
                        and f["negative"] != g["negative"]
                        and f["day"] == g["day"]
                        for g in goal
                    )
                    for f in frames
                )
                for tag in tags:
                    groups[tag][arm].append(stats)
    summary = {k: {arm: total(v) for arm, v in g.items()} for k, g in groups.items()}
    save(work / "followup-picks.json", predictions)
    save(work / "followup.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    for key, arms in run(args.folder).items():
        print(
            key,
            [
                (
                    v["documents"],
                    v["exact"],
                    v["opposite_sign"],
                    v["gold"],
                    v["matched"],
                    v["proposals"],
                    v["wrong_time"],
                )
                for v in arms.values()
            ],
        )
