"""Independent public recount. No embeddings, learned weights or scoring code."""

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from q53_data import load, save, sha
from q55b_generate import parse

ARMS = ("q56_9", "q56_29", "q65e_9", "q65e_29", "switch", "predicate")
LIMITS = {"switch": 0.0, "predicate": 0.10}


def reason(frame, gold):
    if frame is None:
        return "unrouted"
    errors = [
        name
        for name, keys in [
            ("roles", ("actor", "recipient")),
            ("verb", ("verb",)),
            ("sign", ("negative",)),
            ("payload", ("count", "item")),
        ]
        if any(frame[k] != gold[k] for k in keys)
    ]
    return "+".join(errors) or "correct"


def verify(offers, pick, trace):
    indices = pick["indices"]
    if not offers:
        if trace or indices or pick["gains"]:
            raise ValueError("missing route emitted a fact")
        return dict.fromkeys(ARMS)
    if len(offers) != 29 or any(f is None for f in offers):
        raise ValueError("invalid wide menu")
    if set(indices) != set(ARMS) or set(trace) != set(ARMS):
        raise ValueError("missing arm")
    for arm, j in indices.items():
        if type(j) is not int or not 0 <= j < (9 if arm.endswith("_9") else 29):
            raise ValueError("index outside charged menu")
    pred = {a: offers[j] for a, j in indices.items()}
    small, wide = pred["q65e_9"], pred["q65e_29"]
    for arm, threshold in LIMITS.items():
        alt = small if arm == "switch" else {**wide, "verb": small["verb"]}
        gain = pick["gains"].get(arm)
        if gain is None:
            if indices[arm] != indices["q65e_29"]:
                raise ValueError("missing gain on intervention")
            continue
        if (
            alt == wide
            or alt not in offers
            or pred[arm] not in (wide, alt)
            or not math.isfinite(gain)
            or abs(gain) > 1
        ):
            raise ValueError("inadmissible alternative")
        changed = pred[arm] != wide
        # Published gains have eight decimals. Do not infer the sign of a
        # sub-rounding difference at the threshold.
        if abs(gain - threshold) > 5.1e-9 and changed != (gain > threshold):
            raise ValueError("gain disagrees with selection")
        if not changed and indices[arm] != indices["q65e_29"]:
            raise ValueError("wide offer drift")
        if changed and arm == "switch" and indices[arm] != indices["q65e_9"]:
            raise ValueError("switch must use original narrow offer")
    return pred


def audit(folder):
    recorded = load(folder / "receipts.json")["files"]
    totals = load(folder / "results.json")
    for name in ("menu", "picks", "delivery", "gold"):
        file = name + ".json"
        h = totals["gold"] if name == "gold" else recorded[file]
        if sha(folder / file) != h:
            raise ValueError("changed file " + file)
    streams = [
        load(folder / (n + ".json")) for n in ("menu", "picks", "delivery", "gold")
    ]
    groups = defaultdict(Counter)
    counts = defaultdict(lambda: defaultdict(Counter))
    for menu, pick, trace, row in zip(*streams, strict=True):
        frames = [parse(t) for t in menu]
        pred = verify(frames, pick, trace)
        g = row["group"]
        gold = row["fact"]
        c = groups[g]
        n = pred["q65e_9"]
        w = pred["q65e_29"]
        c["n"] += 1
        c["either_exact"] += int(gold in (n, w))
        c["both_wrong"] += int(gold not in (n, w))
        c["shared_wrong_frame"] += int(n == w and w is not None and w != gold)
        c["narrow_only"] += int(n == gold and w != gold)
        c["wide_only"] += int(n != gold and w == gold)
        c["neither_despite_offer"] += int(gold in frames and gold not in (n, w))
        c["neither_missing_offer"] += int(gold not in frames)
        for arm, f in pred.items():
            second = trace.get(arm, {}).get("second")
            passive = trace.get(arm, {}).get("passive")
            if f is not None and passive not in (
                f,
                {**f, "actor": f["recipient"], "recipient": f["actor"]},
            ):
                raise ValueError("passive path changed more than sender")
            # The old receiver overwrote both fields with the new actor.
            # Count that counterfactual using exactly the same received sender.
            if f is not None and f != passive:
                c[arm + "_old_self_transfers"] += 1
                if passive == gold:
                    c[arm + "_passive_recovered"] += 1
            c[arm + "_old_passive_exact"] += int(f == gold and passive == f)
            counts[g][arm].update(
                n=1,
                exact=int(f == gold),
                passive=int(passive == gold),
                second=int(second == gold),
                qualified=int(f == gold and not row.get("day")),
                repairs=int(f == gold and w != gold),
                losses=int(f != gold and w == gold),
                wrong_retained=int(bool(f) and f == second and f != gold),
                changed=int(w != f),
                offered=int(gold in (frames[:9] if arm.endswith("_9") else frames)),
            )
            if arm in LIMITS and f != w:
                tag = (
                    "repair_" + reason(w, gold)
                    if f == gold
                    else "loss_" + reason(f, gold)
                    if w == gold
                    else "wrong_to_wrong"
                )
                c[arm + "_" + tag] += 1
                if f == gold and n != gold:
                    c["beyond_either"] += 1
    if (
        set(groups) != set(totals["groups"])
        or sum(c["n"] for c in groups.values()) != totals["query_count"]
    ):
        raise ValueError("trial rows differ")
    for g, arms in counts.items():
        for a, metrics in arms.items():
            if any(totals["groups"][g]["arms"][a][k] != v for k, v in metrics.items()):
                raise ValueError(f"published tally disagrees for {g}/{a}")
    return dict(groups)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    report = audit(args.folder)
    if args.output:
        save(args.output, report)
    print(json.dumps(report, sort_keys=True))
