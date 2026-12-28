"""Recount Q61 without fitting, encoding or selecting. Join gold only here."""

from collections import Counter, defaultdict
from itertools import product
from operator import itemgetter

from q53_data import load, sha
from q55_frames import FIELDS
from q55_freeze import digest
from q55b_generate import parse
from q61_score import score
from q61_sources import carrier

fact = itemgetter(*FIELDS)


def caption(menu, i):
    if not menu and i is None:
        return None
    if type(i) is not int or not 0 <= i < len(menu) or len(menu) != 9:
        raise ValueError("invalid Q56 index")
    return menu[i]


def read(folder):
    def get(name):
        return load(folder / (name + ".json"))

    for name, record in (
        ("cuts", "audit"),
        ("panel", "audit"),
        ("audit", "lists"),
        ("menu", "lists"),
        ("lists", "choices"),
        ("selected", "choices"),
        ("return", "choices"),
    ):
        if sha(folder / (name + ".json")) != get(record)[name]:
            raise ValueError("changed record " + name)
    rows, cuts, menus, picks = map(get, ("panel", "cuts", "menu", "selected"))
    if cuts.keys() != {r["id"] for r in rows} or menus.keys() != picks.keys():
        raise ValueError("coverage mismatch")
    return rows, cuts, menus, picks


def assemble(rows, cuts, menus, picks):
    out = {}
    used = set()

    def slot(key, span=None):
        used.add(key)
        caption(menus[key], picks[key])
        return {"span": span, "index": picks[key], "menu": menus[key]}

    for r in rows:
        key = digest(r["text"])
        arms = {"whole": [slot(key)], "slots": [slot(key + "/0"), slot(key + "/1")]}
        for arm, spans in cuts[r["id"]].items():
            arms[arm] = [
                slot(digest(carrier(r["text"], *span)), span) for span in spans
            ]
        out[r["id"]] = arms
    if used != menus.keys():
        raise ValueError("unreferenced menu")
    return out


def frames(entries):
    return [parse(caption(s["menu"], s["index"])) for s in entries]


def paired(rows, outputs):
    """Both orders must recover both assertions. Do not count an order twice."""
    pairs = defaultdict(list)
    for row in rows:
        if len(row["gold"]) == 2:
            identity = tuple(sorted(map(fact, row["gold"])))
            pairs[row["block"], row["family"], identity].append(row)
    out = defaultdict(Counter)
    for cases in pairs.values():
        if len(cases) != 2 or cases[0]["gold"] != cases[1]["gold"][::-1]:
            raise ValueError("incomplete order pair")
        a, b = cases
        for arm in outputs[a["id"]]:
            first, second = frames(outputs[a["id"]][arm]), frames(outputs[b["id"]][arm])
            stats = out[arm]
            stats["pairs"] += 1
            stats["both_exact"] += first == a["gold"] and second == b["gold"]
            stats["both_attempted"] += len(first) == len(second) == 2
            stats["consistent"] += (
                len(first) == len(second) == 2
                and None not in first
                and first == second[::-1]
            )
            stats[
                "same_sign_pairs"
                if a["gold"][0]["negative"] == a["gold"][1]["negative"]
                else "opposite_sign_pairs"
            ] += 1
            stats[
                "same_sign_exact"
                if a["gold"][0]["negative"] == a["gold"][1]["negative"]
                else "opposite_sign_exact"
            ] += first == a["gold"] and second == b["gold"]
    return dict(out)


def independent(rows, outputs):
    """Use a second computation for the two strict counts and exact tail."""
    blocks = defaultdict(Counter)
    for r in rows:
        if len(r["gold"]) != 2:
            continue
        for arm in ("learned", "naive"):
            proposed = []
            for s in outputs[r["id"]][arm]:
                i = s["index"]
                proposed.append(None if i is None else parse(s["menu"][i]))
            blocks[r["block"]][arm] += int(proposed == r["gold"])
    deltas = [c["learned"] - c["naive"] for _, c in sorted(blocks.items())]
    extreme = sum(
        abs(sum(x * y for x, y in zip(deltas, signs, strict=True))) >= abs(sum(deltas))
        for signs in product((-1, 1), repeat=len(deltas))
    )
    return {
        **sum(blocks.values(), Counter()),
        "block_deltas": deltas,
        "extreme": extreme,
    }


def evaluate(folder):
    rows, cuts, menus, picks = read(folder)
    predictions = assemble(rows, cuts, menus, picks)
    results = score(rows, predictions)
    check = independent(rows, predictions)
    if any(results["primary"][k] != v for k, v in check.items()):
        raise ValueError("independent recount failed")
    results["paired_orders"] = paired(rows, predictions)
    return results


def transport(folder):
    rows, cuts, menus, picks = read(folder)
    returns = load(folder / "return.json")
    receipt = load(folder / "received.json")
    if receipt["choices"] != sha(folder / "choices.json"):
        raise ValueError("return receipt mismatch")
    indices = receipt["indices"]
    chosen = {caption(menus[k], i) for k, i in picks.items() if i is not None}
    if set(map(digest, chosen)) != returns.keys() or returns.keys() != indices.keys():
        raise ValueError("incomplete return")
    counts = Counter()
    after = {}
    for s in chosen:
        key = digest(s)
        t = caption(returns[key], indices[key])
        after[s] = parse(t)
        counts["captions"] += 1
        counts["same_words"] += s == t
        counts["same_frame"] += parse(s) == after[s]
    out = defaultdict(Counter)
    outputs = assemble(rows, cuts, menus, picks)
    for r in rows:
        for arm, entries in outputs[r["id"]].items():
            before = frames(entries)
            received = [after.get(caption(e["menu"], e["index"])) for e in entries]
            stats = out[arm]
            stats["reports"] += 1
            stats["original_exact"] += before == r["gold"]
            stats["return_exact"] += received == r["gold"]
            stats["changed"] += before != received
            stats["stable_wrong_nonempty"] += (
                bool(before)
                and before == received
                and before != r["gold"]
                and None not in before
            )
    return {"distinct": dict(counts), "arms": dict(out)}
