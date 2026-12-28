"""Recount the public placement scores by matching text, never by row order."""

from collections import Counter, defaultdict
from hashlib import sha256

import numpy as np
from q53_data import load, sha
from q55_frames import PAST, PEOPLE
from q55b_generate import phrase
from q62_recount import _contrast, _predictions, fields, frame, roles

BASES = ("q56", "matched", "q62", "roles")
ARMS = ("fusion", *BASES, "ungated")
VIEWS = {
    ("clean", "clean"),
    ("prefix", "yes"),
    ("prefix", "no"),
    ("suffix", "yes"),
    ("suffix", "no"),
}


def _group(rows, modifier=False):
    """Independently identify five views of each literal transfer."""
    groups = defaultdict(dict)
    dyads = defaultdict(set)
    for r in rows:
        pos, sign = view = (r["panel"], r["noise"])
        g, verb = r["gold"], r["proposal"]
        if (
            view not in VIEWS
            or type(g["negative"]) is not bool
            or type(g["count"]) is not int
        ):
            raise ValueError("malformed view")
        if pos == "clean":
            clause = r["text"][:-1]
            if verb is not None:
                raise ValueError("unexpected proposal")
        else:
            first, last = r["text"][:-1].split(", ")
            clause, proposal = (last, first) if pos == "prefix" else (first, last)
            suffix = ("not " if sign == "no" else "") + f"to {verb} the {g['item']}"
            if (
                verb not in PAST
                or verb == g["verb"]
                or proposal.lower()
                not in {
                    s + suffix
                    for s in (
                        "despite an earlier request ",
                        "despite the initial proposal ",
                    )
                }
            ):
                raise ValueError("proposal wording or sign")
        clause = clause[0].upper() + clause[1:] + "."
        target = clause.split(" that ", 1)[1]
        if modifier:
            if target.count("actually ") != 1:
                raise ValueError("missing modifier")
            target = target.replace("actually ", "")
        if not r["text"].endswith(".") or target != phrase(g, r["style"]):
            raise ValueError("target mismatch")
        if view in groups[clause]:
            raise ValueError("duplicate view")
        groups[clause][view] = r
        dyads[r["block"]].add(tuple(sorted(roles(g))))
    if (
        len(groups) != 512
        or set(dyads) != set(range(16))
        or any(len(v) != 1 for v in dyads.values())
        or len(set.union(*dyads.values())) != 16
    ):
        raise ValueError("invalid dyad coverage")
    for pair in dyads.values():
        a, b = next(iter(pair))
        if (a in PEOPLE[:8]) == (b in PEOPLE[:8]):
            raise ValueError("unexpected dyad")
    for views in groups.values():
        if (
            views.keys() != VIEWS
            or len(
                {(r["block"], r["style"], fields(r["gold"])) for r in views.values()}
            )
            != 1
        ):
            raise ValueError("incomplete matched views")
        for sign in ("yes", "no"):
            left = views["prefix", sign]["text"][:-1].lower().split(", ")
            right = views["suffix", sign]["text"][:-1].lower().split(", ")
            if left != right[::-1]:
                raise ValueError("proposal differs across positions")
        if (
            views["prefix", "yes"]["text"].replace(" to ", " not to ", 1)
            != views["prefix", "no"]["text"]
        ):
            raise ValueError("proposal changed beyond negation")
    if Counter(r["block"] for r in rows) != dict.fromkeys(range(16), 160):
        raise ValueError("unbalanced dyads")
    return groups


def verify(folder):
    """Raise on discrepancies in the locked selections, paired effects or gate."""

    def read(name):
        return load(folder / (name + ".json"))

    for receipt, files in (
        ("freeze", ("panel",)),
        ("lists", ("freeze", "menu", "captions")),
        ("choices", ("picks", "lists")),
    ):
        lock = read(receipt)
        if any(sha(folder / (k + ".json")) != lock[k] for k in files):
            raise ValueError("broken receipt " + receipt)
    groups = _group(read("panel"), modifier=read("freeze").get("edit") == "actually")
    captions, menus, picks = read("captions"), read("menu"), read("picks")
    if menus.keys() != picks.keys() or len(menus) != 2560:
        raise ValueError("missing predictions")
    results = read("results")
    counts = defaultdict(Counter)
    hits = defaultdict(list)
    for views in groups.values():
        decisions = {}
        for view, r in views.items():
            key = sha256(r["text"].encode()).hexdigest()
            ids, p = menus[key], picks[key]
            if any(type(i) is not int or not 0 <= i < len(captions) for i in ids):
                raise ValueError("caption index")
            menu = [captions[i] for i in ids]
            _predictions(
                menu, {k + "_13": p[m] for k, m in zip(("q62", "q56", "matched"), ARMS)}
            )
            pos, g = r["panel"], r["gold"]
            counts[pos]["offered"] += any(frame(t) == g for t in menu)
            counts[pos]["active"] += p.get("active", False)
            for arm in ARMS:
                j = p[arm]
                if (not menu and j is not None) or (
                    menu and (type(j) is not int or not 0 <= j < 13)
                ):
                    raise ValueError("invalid pick")
                f = frame(menu[j]) if menu else None
                decisions[arm, view] = f
                c = counts[pos, arm]
                c["fact"] += f == g
                c["direction"] += f is not None and roles(f) == roles(g)
                c["polarity"] += f is not None and f["negative"] == g["negative"]
                c["verb"] += f is not None and f["verb"] == g["verb"]
                c["proposed"] += f is not None and f["verb"] == r["proposal"]
            if pos != "clean":
                hits[pos, "fact"].append(
                    [r["block"], *(decisions[m, view] == g for m in ARMS)]
                )
                hits[pos, "direction"].append(
                    [
                        r["block"],
                        *(
                            decisions[m, view] is not None
                            and roles(decisions[m, view]) == roles(g)
                            for m in ARMS
                        ),
                    ]
                )
        for arm in ARMS:
            for pos in ("prefix", "suffix"):
                counts[pos, arm]["sign_changes"] += (
                    decisions[arm, (pos, "yes")] != decisions[arm, (pos, "no")]
                )
            counts["position"][arm] += sum(
                decisions[arm, ("prefix", s)] != decisions[arm, ("suffix", s)]
                for s in ("yes", "no")
            )
    if counts["position"] != results["position_changes"]:
        raise ValueError("position changes")
    draws = np.random.default_rng(620342).integers(0, 16, size=(20000, 16))
    passed = all(
        counts["clean", "fusion"]["fact"] >= counts["clean", m]["fact"]
        for m in BASES[:2]
    )
    for pos in ("clean", "prefix", "suffix"):
        d = results[pos]
        if (
            d["n"] != (512 if pos == "clean" else 1024)
            or any(d[k] != v for k, v in counts[pos].items())
            or any(d[m] != counts[pos, m] for m in ARMS)
        ):
            raise ValueError("outcome discrepancy " + pos)
        if pos == "clean":
            continue
        for i, m in enumerate(BASES, 2):
            for metric in ("fact", "direction"):
                stat = _contrast(hits[pos, metric], i, draws)
                if {
                    k: v for k, v in stat.items() if k not in ("n", "q62", "baseline")
                } != d["paired"][m][metric]:
                    raise ValueError(
                        "effect discrepancy " + pos + " " + m + " " + metric
                    )
                if m in BASES[:2]:
                    passed &= (
                        (stat["ci_pp"][0] > 0 and stat["p"] < 0.05)
                        if metric == "fact"
                        else stat["ci_pp"][0] > -2
                    )
    if passed is not results["follow_up_passed"]:
        raise ValueError("gate discrepancy")
    return {
        "matched_groups": len(groups),
        "reports": len(menus),
        "paired_effects": 16,
        "follow_up_passed": passed,
    }
