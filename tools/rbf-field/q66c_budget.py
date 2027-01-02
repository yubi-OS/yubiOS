"""Post-trial accounting of nine vs 29 proposals using identical observations."""

import argparse
from collections import Counter
from pathlib import Path

from q53_data import load, save
from q55b_generate import parse
from q66c_measure import FIELDS, paired
from q66c_scenarios import TRIAL


def analyze(work):
    labels = load(TRIAL / "reports-gold.json")
    rows = load(work / "orders.json")[:5120]
    frames = list(map(parse, load(work / "captions.json")))
    delivery = load(work / "delivery.json")
    correct = {n: [] for n in ("nine", "wide", "native_nine")}
    changes = Counter()
    repairs = Counter()
    losses = Counter()
    for label, row in zip(labels, rows, strict=True):
        if not row:
            for values in correct.values():
                values.append(False)
            continue
        gold = label["fact"]
        indices, entries, *_ = row
        menu, wide, nine, _ = entries[indices[-1]]
        base, _, old, _ = entries[indices[0]]
        small, big = menu[nine], menu[wide]
        added = not any(frames[j] == gold for j in menu[:9]) and any(
            frames[j] == gold for j in menu[9:]
        )
        changes["newly_available"] += added
        changes["wide_used_added_position"] += wide >= 9
        changes["recovered_new"] += added and frames[big] == gold
        changes["wide_only_correct_on_old_support"] += (
            not added and frames[big] == gold and frames[small] != gold
        )
        changes["different_position"] += wide != nine
        changes["different_fact"] += frames[small] != frames[big]
        for name, idx in (("nine", small), ("wide", big), ("native_nine", base[old])):
            _, _, texts, j, _, _ = delivery[str(idx)]
            final = parse(texts[j]) if texts else None
            correct[name].append(final == gold)
        for good, bad, counts in ((small, big, repairs), (big, small, losses)):
            if frames[good] == gold and frames[bad] != gold:
                fields = [key for key in FIELDS if gold[key] != frames[bad][key]]
                counts["+".join(fields)] += 1
    return {
        "direct": changes,
        "nine_repairs_by_wrong_field": repairs,
        "nine_losses_by_wrong_field": losses,
        "delivered_nine_vs_wide": paired(correct["nine"], correct["wide"]),
        "delivered_nine_vs_native_nine": paired(
            correct["nine"], correct["native_nine"]
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, nargs="?")
    args = parser.parse_args()
    result = analyze(args.work or TRIAL)
    if args.work:
        save(args.work / "budget.json", result)
    elif result != load(TRIAL / "budget.json"):
        raise ValueError("budget recount drift")
    print(result)
