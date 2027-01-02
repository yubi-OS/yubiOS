"""Reconstruct the Q66c engineering trial from public choices and scalar differences."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from q53_data import load, save
from q55b_generate import parse
from q66_switch_run import orient
from q66c_inventory import recount
from q66c_pipeline import ARMS, PREFIX
from q66c_scenarios import TRIAL
from q66c_score import switch

DRAWS = 20000
SEED = 6632491
WIDE = ARMS + PREFIX
PAID = ("cosine18", "cosine58")
POLICIES = WIDE + PAID
FIELDS = ("actor", "recipient", "verb", "count", "negative", "item")


def paired(x, y):
    delta = np.array(x, dtype=int) - np.array(y, dtype=int)
    if delta.shape != (5120,):
        raise ValueError("unexpected paired panel")
    by_block = delta.reshape(64, 80).mean(1)
    draws = np.random.default_rng(SEED).integers(64, size=(DRAWS, 64))
    scores = by_block[draws].mean(1)
    return {
        "repairs": int(sum(delta == 1)),
        "losses": int(sum(delta == -1)),
        "delta": float(delta.mean()),
        "better_blocks": int(sum(by_block > 0)),
        "worse_blocks": int(sum(by_block < 0)),
        "lower": float(np.quantile(scores, 0.05 / 12)),
    }


def counterfactuals(labels, choices):
    """Score sensitivity and invariance separately, counting any missing route as failure."""
    cells = defaultdict(dict)
    for r, v in zip(labels, choices, strict=True):
        if r["kind"] not in ("plain", "same", "different"):
            key = (r["block"], r["kind"])
            cells[key][r["fact"]["count"], r["other"]] = v
    if len(cells) != 512 or any(len(c) != 4 for c in cells.values()):
        raise ValueError("incomplete number quartet")
    out = defaultdict(Counter)
    for (_, kind), values in cells.items():
        a, b = sorted({i for i, j in values})
        c, d = sorted({j for i, j in values})
        for k in (kind, "all"):
            dst = out[k]
            dst["quartets"] += 1
            dst["both_edits_correct"] += all(v == i for (i, j), v in values.items())
            dst["count_changes"] += sum(
                values[a, j] is not None
                and values[b, j] is not None
                and values[a, j] != values[b, j]
                for j in (c, d)
            )
            dst["count_both_correct"] += sum(
                (values[a, j], values[b, j]) == (a, b) for j in (c, d)
            )
            dst["nuisance_unchanged"] += sum(
                values[i, c] is not None and values[i, c] == values[i, d]
                for i in (a, b)
            )
            dst["nuisance_both_correct"] += sum(
                values[i, c] == values[i, d] == i for i in (a, b)
            )
    return out


def delivered(receipt, frame):
    actor, gap, back, pos, offsets, distance = receipt
    names = sorted((frame["actor"], frame["recipient"]))
    if not np.isfinite(gap) or abs(gap) > 2.000001 or names[int(gap < 0)] != actor:
        raise ValueError("passive sender")
    if not back:
        if (pos, offsets, distance) != (None, None, None):
            raise ValueError("empty return")
        return orient(frame, actor), None
    if (
        len(back) != 29
        or len(set(back)) != 29
        or len(offsets) != 29
        or not 0 <= pos < 29
        or offsets[pos] != 0
        or not np.isfinite(offsets).all()
        or np.max(np.abs(offsets)) > 2.000001
        or not -1e-10 <= distance <= 2.000001
    ):
        raise ValueError("return offsets")
    final = parse(back[pos])
    if not final:
        raise ValueError("invalid return")
    return orient(frame, actor), final


def ballot(order, frames, offsets):
    """Rebuild the two gates, both budgets, and strict cosine tie policy."""
    mapping, choices, pp, p, rank = order
    if (
        len(mapping) != 6
        or sorted(set(mapping)) != list(range(len(choices)))
        or mapping[0] != 0
    ):
        raise ValueError("menu mapping")
    if (
        mapping[3] != mapping[1 if switch(pp) else 0]
        or mapping[5] != mapping[4 if switch(p) else 0]
    ):
        raise ValueError("gate action")
    if (mapping[1] == 0) != (pp is None) or (mapping[4] == 0) != (p is None):
        raise ValueError("agreement")
    first = choices[0][0]
    counts = set()
    for h, (ids, j, k, r) in enumerate(choices):
        if (
            len(ids) != 29
            or len(set(ids)) != 29
            or min(ids) < 0
            or max(ids) >= len(frames)
            or not 0 <= j < 29
            or not 0 <= r < len(offsets)
            or ((h == 0 or h == mapping[-1]) != (k is not None))
            or (k is not None and not 0 <= k < 9)
        ):
            raise ValueError("menu positions")
        n = frames[ids[0]]["count"]
        if n in counts or any(
            frames[i] != {**frames[base], "count": n}
            for i, base in zip(ids, first, strict=True)
        ):
            raise ValueError("changed fields")
        counts.add(n)
    if (
        sorted(rank) != list(range(2, 12))
        or rank[0] != frames[choices[mapping[4]][0][0]]["count"]
    ):
        raise ValueError("rank")
    if offsets[choices[0][-1], choices[0][1]] != 0:
        raise ValueError("cosine origin")
    action = {}
    for name, h in zip(WIDE, [*mapping, 0, mapping[-1]], strict=True):
        ids, j, k, r = choices[h]
        use9 = name in PREFIX
        pos = k if use9 else j
        action[name] = (ids[:9] if use9 else ids, ids[pos], float(offsets[r, pos]))
    for name, old, new in (
        ("cosine18", "nine", "event_nine"),
        ("cosine58", "original", "event"),
    ):
        left, right = action[old], action[new]
        winner = right if right[2] > left[2] else left
        action[name] = (list(dict.fromkeys(left[0] + right[0])), winner[1], winner[2])
    return action


def score(work):
    words = load(work / "captions.json")
    frames = list(map(parse, words))
    if not all(frames) or len(set(words)) != len(words):
        raise ValueError("caption table")
    support = recount(load(work / "support.json"))
    orders = load(work / "orders.json")
    delivery = load(work / "delivery.json")
    transport = load(work / "transport.json")
    if (
        transport["arms"] != list(ARMS)
        or len(orders) != 5280
        or len(transport["margins"]) != len(orders)
    ):
        raise ValueError("transport length")
    with np.load(work / "differences.npz", allow_pickle=False) as f:
        offsets = f["direct"]
    if (
        offsets.ndim != 2
        or offsets.shape[1] != 29
        or not np.isfinite(offsets).all()
        or np.max(abs(offsets)) > 2.000001
    ):
        raise ValueError("offsets")
    receipts = {int(i): delivered(row, frames[int(i)]) for i, row in delivery.items()}
    totals = defaultdict(lambda: defaultdict(Counter))
    keys = defaultdict(set)
    picked = set()
    chart = Counter()
    coverage = defaultdict(lambda: defaultdict(Counter))
    outcomes = defaultdict(list)
    counts = defaultdict(list)
    rows = load(TRIAL / "reports-gold.json")
    open_rows = load(TRIAL / "open-gold.json")
    if (
        len(rows) != 5120
        or len(open_rows) != 160
        or any(len(x) != 5280 for x in support.values())
    ):
        raise ValueError("wrong panel")
    decisions = Counter()
    seen = 0
    for i, (r, order) in enumerate(zip(rows + open_rows, orders, strict=True)):
        familiar = i < len(rows)
        f = r["fact"]
        kind = r["kind"]
        if bool(order) != bool(support["no_filter"][i]):
            raise ValueError("route drift")
        action = ballot(order, frames, offsets) if order else {}
        if order:
            if [entry[3] for entry in order[1]] != list(
                range(seen, seen + len(order[1]))
            ):
                raise ValueError("difference row order")
            seen += len(order[1])
            for _, win, _ in action.values():
                picked.add(win)
        event_id = action["event"][1] if order else None
        event = receipts[event_id][1] if order else None
        for rule, accepted in support.items():
            keep = accepted[i]
            for group in (
                ("familiar",)
                if familiar
                else (kind,)
                if kind == "known"
                else (kind, "unavailable")
            ):
                coverage[rule][group].update(
                    n=1,
                    kept=keep,
                    issued=int(bool(keep and event)),
                    correct=int(bool(keep and event == f)),
                    incorrect=int(bool(keep and event and event != f)),
                )
        if not familiar:
            continue
        if r["block"] != i // 80:
            raise ValueError("dyad order")
        if order:
            mapping = order[0]
            decisions["disagreements"] += mapping[4] != 0
            decisions["switches"] += mapping[5] != 0
            left = frames[action["original"][1]]
            names = sorted((left["actor"], left["recipient"]))
            if names == sorted((f["actor"], f["recipient"])):
                chart["eligible"] += 1
                for k, value in zip(
                    transport["stages"], transport["margins"][i], strict=True
                ):
                    chart[k] += value * (1 if f["actor"] == names[0] else -1) > 0
            rank = order[4].index(f["count"]) + 1
            for cutoff in (1, 2, 3):
                decisions[f"event_top{cutoff}"] += rank <= cutoff
        for a in POLICIES:
            ids = []
            direct = passive = second = None
            if order:
                ids, win, _ = action[a]
                keys[a].update(ids)
                direct = frames[win]
                passive, second = receipts[win]
            ok = bool(f == second)
            outcomes[a].append(ok)
            number = direct["count"] if direct else None
            counts[a].append(number)
            measure = Counter(
                n=1,
                offers=len(ids),
                missing=int(not order),
                count=int(number == f["count"]),
                eligible=int(any(frames[t] == f for t in ids)),
                direct=int(direct == f),
                passive=int(passive == f),
                returned=int(ok),
                stable_wrong=int(bool(direct and direct == second and not ok)),
                nuisance=int(r.get("other") is not None and number == r["other"]),
            )
            for field in FIELDS:
                measure["returned_" + field] = int(
                    bool(second and second[field] == f[field])
                )
            for k in ("all", kind):
                totals[k][a].update(measure)
    if seen != len(offsets) or picked != set(receipts):
        raise ValueError("incomplete comparison")
    return {
        "seed": SEED,
        "draws": DRAWS,
        "tail": 0.05 / 12,
        "blocks": 64,
        "direct_offsets": int(offsets.size),
        "totals": totals,
        "decision": decisions,
        "chart": chart,
        "coverage": coverage,
        "distinct_direct": {k: len(v) for k, v in keys.items()},
        "paired": {
            a: paired(outcomes["event"], outcomes[a]) for a in POLICIES if a != "event"
        },
        "edits": {a: counterfactuals(rows, counts[a]) for a in ARMS},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", nargs="?", type=Path)
    args = parser.parse_args()
    result = score(args.work or TRIAL)
    if args.work:
        save(args.work / "scores.json", result)
    elif result != load(TRIAL / "scores.json"):
        raise ValueError("Q66c score mismatch")
    for k, stats in result["totals"]["all"].items():
        print(
            k,
            [
                stats[x]
                for x in (
                    "count",
                    "eligible",
                    "direct",
                    "passive",
                    "returned",
                    "missing",
                )
            ],
        )
    print(result["paired"])
