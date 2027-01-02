"""Post-hoc Q66 predicate expansion with fixed Q65e non-verb fields."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_frames import PAST
from q55b_generate import parse
from q66_switch import archive, matrix, required

FORMS = {
    **PAST,
    "courier": "couriered",
    "dispatch": "dispatched",
    "donate": "donated",
    "forward": "forwarded",
    "deliver": "delivered",
    "transfer": "transferred",
    "ship": "shipped",
    "pass on": "passed on",
}
VERBS = tuple(FORMS)


def caption(frame, verb):
    action = "did not " + verb if frame["negative"] else FORMS[verb]
    return f"{frame['actor']} {action} {frame['count']} {frame['item']} to {frame['recipient']}."


def setup(work, primary):
    # No fresh source strings, labels, group IDs or test-side predicates enter here.
    receipts = load(work / "receipts.json")
    for name in (
        "picks.json",
        "menu.json",
        "sources.f32",
        "needed.json",
        "needed.f32",
        "return.json",
        "return.f32",
    ):
        if sha(work / name) != receipts["files"][name]:
            raise ValueError("changed vector input " + name)
    if sha(primary / "choices.json") != receipts["primary"]:
        raise ValueError("historical kit mismatch")
    bank = archive(primary)
    for tag in ("needed", "return"):
        texts = load(work / (tag + ".json"))
        if set(texts).intersection(bank) or len(texts) != len(set(texts)):
            raise ValueError("non-disjoint cache")
        bank.update(zip(texts, matrix(work / (tag + ".f32"), len(texts)), strict=True))
    frames = []
    for m, p in zip(load(work / "menu.json"), load(work / "picks.json"), strict=True):
        if not m and not p["indices"]:
            frames.append(None)
            continue
        j = p["indices"]["q65e_29"]
        if len(m) != 29 or type(j) is not int or not 0 <= j < 29:
            raise ValueError("invalid Q65e choice")
        frame = parse(m[j])
        if not frame:
            raise ValueError("malformed caption")
        frames.append(frame)
    menus = [[caption(f, v) for v in VERBS] if f else [] for f in frames]
    need = required(menus, bank)
    cost = {}
    for k in (6, 14):
        captions = [s for m in menus for s in m[:k]]
        cost[str(k)] = {
            "logical": len(captions),
            "distinct": len(set(captions)),
            "fresh": len(set(captions) - bank.keys()),
        }
    return frames, menus, bank, need, cost


def decide(row, menu, bank):
    if not menu:
        return [None, None]
    if len(menu) != len(VERBS):
        raise ValueError("incomplete predicate expansion")
    scores = unit(np.stack([bank[t] for t in menu])) @ unit(row)[0]
    if not np.isfinite(scores).all():
        raise ValueError("invalid cosine")
    return [int(np.argmax(scores[:k])) for k in (6, 14)]


def evaluate(frames, choices, gold):
    # A correct six-field fact must be available before it can be selected.
    result = defaultdict(lambda: defaultdict(Counter))
    for frame, ids, label in zip(frames, choices, gold, strict=True):
        target = label["fact"]
        stats = result[label["group"]]
        for arm, j, width in zip(
            ("q65e_29", "active6", "active14"), [None, *ids], (0, 6, 14), strict=True
        ):
            selected = frame
            offered = frame == target
            if width and frame:
                if type(j) is not int or not 0 <= j < width:
                    raise ValueError("invalid expanded index")
                selected = {**frame, "verb": VERBS[j]}
                offered = (
                    target["verb"] in VERBS[:width]
                    and {**frame, "verb": target["verb"]} == target
                )
            exact = selected == target
            stats[arm].update(
                n=1,
                routed=int(bool(frame)),
                exact=int(exact),
                qualified=int(exact and not label.get("day")),
                verb=int(bool(selected) and selected["verb"] == target["verb"]),
                repairs=int(exact and frame != target),
                losses=int(frame == target and not exact),
            )
            if width:
                stats[arm].update(offered=int(offered))
        six = bool(frame) and {**frame, "verb": VERBS[ids[0]]} == target
        full = bool(frame) and {**frame, "verb": VERBS[ids[1]]} == target
        stats["active14"].update(
            repair_vs_six=int(full and not six), loss_vs_six=int(six and not full)
        )
    return result


def score(work, frames, menus, bank, need, cost):
    if load(work / "expand.json") != need:
        raise ValueError("expanded key order changed")
    bank.update(zip(need, matrix(work / "expand.f32", len(need)), strict=True))
    vectors = matrix(work / "sources.f32", len(frames))
    picks = [decide(x, m, bank) for x, m in zip(vectors, menus, strict=True)]
    # Prediction is complete before opening gold. No label enters the chooser.
    report = evaluate(frames, picks, load(work / "gold.json"))
    save(
        work / "expanded.json",
        {
            "scope": "post-hoc active predicate diagnostic",
            "verbs": list(VERBS),
            "cost": cost,
            "queries": len(frames),
            "index_columns": ["active6", "active14"],
            "indices": picks,
            "groups": report,
            "files": {
                f: sha(work / f)
                for f in ("receipts.json", "expand.json", "expand.f32", "gold.json")
            },
            "reader": sha(Path(__file__)),
        },
    )
    return {g: {arm: c["exact"] for arm, c in r.items()} for g, r in report.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "score"))
    parser.add_argument("work", type=Path)
    parser.add_argument("--primary", type=Path)
    args = parser.parse_args()
    work = args.work
    frames, menus, bank, need, cost = setup(
        work, args.primary or work.parent / "primary"
    )
    if args.action == "prepare":
        save(work / "expand.json", need)
        print(cost)
    else:
        print(score(work, frames, menus, bank, need, cost))


if __name__ == "__main__":
    main()
