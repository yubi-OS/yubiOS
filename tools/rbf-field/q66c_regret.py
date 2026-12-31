"""Post-pilot diagnosis. No changes to the switch, keys or delivery."""

import argparse
from collections import Counter, defaultdict

from q53_data import load, save
from q55b_generate import parse
from q66c_panel import ROOT
from q66c_score import score


def diagnose():
    if score(ROOT) != load(ROOT / "vector.json"):
        raise ValueError("base replay differs")
    facts = [r for r in load(ROOT / "labels.json") if r["fact"]]
    delivery = load(ROOT / "delivery.json")
    decisions = []
    totals = defaultdict(Counter)
    for r, order in zip(facts, load(ROOT / "orders.json"), strict=True):
        menus, picks, p, chosen, differences = order
        outcomes = []
        for m, j in zip(menus, picks, strict=True):
            _, _, back, pos, *_ = delivery[str(m[j])]
            outcomes.append(bool(back) and parse(back[pos]) == r["fact"])
        delta = differences[2][picks[2]]
        nearest = 2 if delta > 0 else 0
        old, paired, alt = map(int, outcomes)
        decisions.append([delta, nearest, outcomes])
        for name in ("all", r["kind"]):
            totals[name].update(
                n=1,
                disagree=int(p is not None),
                old=old,
                paired=paired,
                ordinary=alt,
                selective=int(outcomes[chosen]),
                cosine=int(outcomes[nearest]),
                cosine_fixed=int(outcomes[nearest] and not old),
                cosine_broken=int(old and not outcomes[nearest]),
                reachable=old or alt,
                reachable_with_paired=old or alt or paired,
                missed_repair=int(alt and not old and chosen == 0),
                damage=int(old and not alt and chosen == 2),
            )
    for name, row in totals.items():
        if row["selective"] + row["missed_repair"] + row["damage"] != row["reachable"]:
            raise ValueError(name)
    return {"totals": totals, "rows": decisions}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    options = parser.parse_args()
    path = ROOT / "regret.json"
    result = diagnose()
    if options.write:
        save(path, result)
    if result != load(path):
        raise ValueError("changed diagnosis")
    for group, counts in result["totals"].items():
        print(group, counts)
