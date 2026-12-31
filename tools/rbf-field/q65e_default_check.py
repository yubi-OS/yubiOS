"""Check the promoted reader against the primary seal and account for menu growth."""

import argparse
import json
from collections import Counter
from pathlib import Path

import ssm
import torch
from q53_data import load
from q55_freeze import digest
from q55b_generate import Generator
from q61_run import Frozen
from q63_predicate import AllVerbs
from q65_run import Q65E
from q65d_guard_audit import inputs


def check(kit, weights):
    rows, vectors, menus, captions, keys, picks = inputs(kit, Q65E)
    feedback = Frozen(dict(zip(captions, keys, strict=True)))
    if ssm._selector_mode("auto", weights) != "q65e":
        raise ValueError("expected the standard installation")
    reader = ssm._selector("auto", weights)
    generator = AllVerbs(Generator(weights))
    count = Counter()
    for row in rows:
        if len(row["facts"]) != 1:
            continue
        text = row["text"]
        key = digest(text)
        competitive = row["type"] in ("request", "agenda") and row["view"] != "clean"
        if not menus[key]:
            count["unrouted_competitive"] += int(competitive)
            continue
        result = ssm.decode(vectors[text], generator, feedback, selector=reader)
        options, selected = result["options"], result["selected"]
        expected = picks[key][Q65E.arms.index("q65e")]
        if (
            [o["text"] for o in options] != [captions[i] for i in menus[key]]
            or selected["selector"] != "q65e"
            or selected["index"] != expected
            or result["verified"]
            or selected["verified"]
        ):
            raise ValueError(f"default differs from Q65e on {key}")
        count["matched"] += 1
        if not competitive:
            continue
        # Use gold only after generation and selection. Both widths share a prefix.
        correct = [o["frame"] == row["facts"][0] for o in options]
        narrow = picks[key][Q65E.arms.index("nine")]
        if not 0 <= narrow < 9:
            raise ValueError("invalid narrow choice")
        if any(correct[:9]):
            outcome = (("both_wrong", "repair"), ("loss", "both_right"))
            bucket = outcome[correct[narrow]][correct[expected]]
            count[bucket] += 1
            if bucket == "loss":
                count["loss_outside_prefix"] += int(expected >= 9)
                changed = {
                    k for k, v in row["facts"][0].items() if selected["frame"][k] != v
                }
                if changed == {"verb"}:
                    count["loss_verb_only"] += 1
        elif any(correct):
            count["added_right" if correct[expected] else "added_wrong"] += 1
        else:
            count["uncovered"] += 1
    return dict(sorted(count.items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=Path)
    parser.add_argument("weights", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    report = check(args.primary, args.weights)
    print(json.dumps(report))
    if report != load(Q65E.root / "promotion.json"):
        raise ValueError("Q65e default replay changed")
