"""Rescore sealed selections. All comparisons keep complete participant blocks."""

from collections import Counter, defaultdict
from itertools import groupby

from q53_data import load, sha
from q55_freeze import digest
from q55b_generate import parse
from q62_score import contrast, roles
from q63_panel import PANELS, ROOT, VIEWS
from q63_recount import COMPARISONS, paired, recount
from q63_run import ARMS


def audit(folder):
    receipts = [
        ("audit", "panel"),
        ("lists", "menu"),
        ("lists", "captions"),
        ("choices", "picks"),
        ("choices", "selected"),
        ("choices", "lists"),
    ]
    for lock, field in receipts:
        if load(folder / (lock + ".json"))[field] != sha(folder / (field + ".json")):
            raise ValueError("broken receipt " + field)
    picks = load(folder / "picks.json")
    if any(set(x) != set(ARMS) for x in picks.values()):
        raise ValueError("missing arm")
    return recount(folder), paired(folder)


def changes(rows, arm, ignore):
    table = defaultdict(list)
    for r in rows:
        if r["noise"] == "clean":
            continue
        key = tuple(
            r[k]
            for k in ("block", "form", "flip", "neg", "position", "noise")
            if k != ignore
        )
        table[key].append(r)
    c = Counter()
    for pair in table.values():
        if len(pair) != 2:
            raise ValueError("unpaired intervention")
        a, b = pair
        c["pairs"] += 1
        c["changed"] += a["answers"][arm] != b["answers"][arm]
        for k in ("direction", "fact"):
            c["both_" + k] += a["hits"][arm][k] and b["hits"][arm][k]
    return dict(c)


def stats(rows, arm):
    c = Counter()
    for r in rows:
        c.update(r["hits"][arm])
    c["n"] = len(rows)
    return dict(c)


def evaluate(folder=ROOT):
    independent, tails = audit(folder)
    panels = load(folder / "panel.json")
    keys = [parse(t) for t in load(folder / "captions.json")]
    menus = load(folder / "menu.json")
    picks = load(folder / "picks.json")
    rows = defaultdict(list)
    for row in panels:
        g = row["gold"]
        k = digest(row["text"])
        menu = [keys[i] for i in menus[k]]
        hits = {}
        answers = {}
        for arm, j in picks[k].items():
            a = menu[j] if j is not None else None
            answers[arm] = a
            hits[arm] = {
                "fact": int(a == g),
                "offered": int(g in menu[: int(arm[-2:])]),
                "direction": int(bool(a) and roles(a) == roles(g)),
                "verb": int(bool(a) and a["verb"] == g["verb"]),
                "polarity": int(bool(a) and a["negative"] == g["negative"]),
                "intrusion": int(bool(a) and a["verb"] == row["proposal"]),
            }
        rows[row["panel"]].append(
            dict(
                row,
                answers=answers,
                hits=hits,
                flip=g["actor"] < g["recipient"],
                neg=g["negative"],
            )
        )
    out = {}
    for name in PANELS:
        sample = rows[name]
        competing = [r for r in sample if r["noise"] != "clean"]
        alone = [r for r in sample if r["noise"] == "clean"]
        groups = [len(list(g)) for _, g in groupby(competing, key=lambda r: r["block"])]
        if (
            groups != [64] * 16
            or len(alone) != 256
            or {(r["position"], r["noise"]) for r in sample} != set(VIEWS)
        ):
            raise ValueError("invalid panel")
        stress = {arm: stats(competing, arm) for arm in ARMS}
        clean = {arm: stats(alone, arm) for arm in ARMS}
        for arm in ARMS:
            if any(stress[arm][k] != v for k, v in independent[name][arm].items()):
                raise ValueError("integer recount differs")
        side = {
            str(k): {
                arm: stats([r for r in competing if r["form"] == k], arm)
                for arm in ARMS
            }
            for k in range(4)
        }
        bypos = {
            p: {
                arm: stats([r for r in competing if r["position"] == p], arm)
                for arm in ARMS
            }
            for p in ("first", "last")
        }
        results = {}
        gates = {"replication": True, "q63": True}
        for a, b in (
            *COMPARISONS,
            ("q63_29", "plain_29"),
            ("q63_29", "q63_13"),
            ("q63_29", "reanchor_29"),
            ("q62b_29", "q62b_13"),
        ):
            pair = a + "-vs-" + b
            effects = {}
            for key in ("fact", "direction"):
                effects[key] = contrast(
                    [r["hits"][a][key] - r["hits"][b][key] for r in competing]
                )
                if (a, b) in COMPARISONS and effects[key]["p"] != tails[name][pair][
                    key
                ]:
                    raise ValueError("tail differs")
            effects["clean_delta"] = clean[a]["fact"] - clean[b]["fact"]
            effects["newly_offered_hits"] = sum(
                r["hits"][a]["fact"] and not r["hits"][b]["offered"] for r in competing
            )
            if (a, b) in COMPARISONS:
                passed = (
                    effects["fact"]["ci_pp"][0] > 0
                    and effects["fact"]["p"] < 0.05
                    and effects["direction"]["ci_pp"][0] > -2
                    and effects["clean_delta"] >= 0
                )
                gates["replication" if a == "q62b_13" else "q63"] &= passed
                effects["pass"] = passed
            results[pair] = effects
        interventions = {
            k: {arm: changes(sample, arm, k) for arm in ARMS}
            for k in ("flip", "noise", "position")
        }
        out[name] = {
            "competing": stress,
            "clean": clean,
            "paired": results,
            "interventions": interventions,
            "position": bypos,
            "forms": side,
            "passed": gates,
        }
    return out, {"counts": independent, "tails": tails}
