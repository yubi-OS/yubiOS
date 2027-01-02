"""Offline Q66d scorer. Public ordered differences suffice for width and risk decisions."""

import argparse
from collections import Counter
from functools import lru_cache

import numpy as np
from q53_data import load, save
from q55_frames import FIELDS, VALUES
from q55b_generate import parse
from q66_width_audit import menus, verb_gap
from q66c_calibration import COSTS, upper
from q66c_inventory import recount
from q66c_measure import delivered
from q66c_preserve import summary
from q66d_panel import ROOT, TRIAL, dyad, panel


def representable(f):
    return (
        set(f) == set(FIELDS)
        and f["actor"] != f["recipient"]
        and all(
            type(f[k]) == type(v[0]) and f[k] in v
            for k, v in zip(FIELDS, VALUES[:6], strict=True)
        )
    )


def cuts():
    words = load(TRIAL / "captions.json")
    historical = [
        (dyad(parse(words[m[0]])), d[:9]) for m, _, _, d in menus(TRIAL, False)
    ]
    gaps = np.abs(verb_gap([x[1] for x in historical]))

    @lru_cache(None)
    def lookup(pair):
        use = [set(pair).isdisjoint(p) for p, _ in historical]
        return float(np.quantile(gaps[use], 0.25, method="lower"))

    for entry in load(TRIAL.parent / "width-audit.json")["q66c"]["folds"]:
        if lookup(tuple(entry["pair"])) != entry["cut"]:
            raise ValueError("historical gap drift")
    return lookup


def expand(m, prefix, lookup):
    if [k for k in FIELDS if parse(m[0])[k] != parse(m[6])[k]] != ["verb"]:
        raise ValueError("ambiguous prefix")
    return bool(abs(verb_gap([prefix])[0]) < lookup(dyad(parse(m[0]))))


def gate(p, c):
    return p is not None and c is not None and p[1] > c * p[2]


def check(row):
    m, a, d, p = row["menu"], row["alt"], np.array(row["differences"]), row["p"]
    if (
        len(set(m)) != 29
        or len(set(a)) != 29
        or len(m) != 29
        or len(a) != 29
        or d.shape != (2, 29)
        or not np.isfinite(d).all()
        or np.max(np.abs(d)) > 2.000001
    ):
        raise ValueError("invalid menus")
    if not (
        0 <= row["nine"] < 9
        and 0 <= row["wide"] < 29
        and 0 <= row["other"] < 29
        and d[0, row["wide"]] == 0
    ):
        raise ValueError("choice drift")
    if (m == a) != (p is None) or (
        p is None and (row["wide"] != row["other"] or not np.array_equal(*d))
    ):
        raise ValueError("count drift")
    if p is not None and (len(p) != 3 or min(p) < 0 or not np.isclose(sum(p), 1)):
        raise ValueError("invalid evidence")
    for i, j in zip(m, a, strict=True):
        if dict(parse(i), count=parse(j)["count"]) != parse(j):
            raise ValueError("not a count intervention")


def estimate(values, pairs):
    """Whole-pair percentile resampling, equal weight per report."""
    keys = sorted(set(pairs))
    totals = np.array(
        [
            [
                sum(x for x, p in zip(values, pairs, strict=True) if p == key),
                pairs.count(key),
            ]
            for key in keys
        ]
    )
    re = np.random.default_rng(66255).integers(len(keys), size=(20000, len(keys)))
    r = totals[re].sum(axis=1)
    return np.quantile(r[:, 0] / r[:, 1], [0.025, 0.975]).tolist()


def comparison(a, b):
    diff = [int(x["full"]) - int(y["full"]) for x, y in zip(a, b, strict=True)]
    pairs = [x["observed_pair"] for x in a]
    valid = all(x["independent_blocks"] for x in a)
    harmed = {p for p, d in zip(pairs, diff, strict=True) if d < 0}
    return {
        "repairs": diff.count(1),
        "losses": diff.count(-1),
        "delta": sum(diff),
        "pairs": len(set(pairs)),
        "harmed_pairs": len(harmed),
        "change_interval": estimate(diff, pairs) if valid else None,
        "harm_upper": upper(len(harmed), len(set(pairs)), 0.05) if valid else None,
    }


def calibrate(cal):
    if any(r["group"] != "calibration" or r["kind"] != "known" for r in cal):
        raise ValueError("unlicensed calibration rows")
    if len(cal) != 128 or sorted(Counter(r["pair"] for r in cal).values()) != [4] * 32:
        raise ValueError("incomplete calibration")
    threshold = []
    for c in COSTS:
        changes = [x for x in cal if gate(x["p"], c)]
        loss = [x for x in changes if x["wide"]["full"] and not x["other"]["full"]]
        gains = sum(x["other"]["full"] and not x["wide"]["full"] for x in changes)
        h = len({x["pair"] for x in loss})
        threshold.append(
            {
                "cost": c,
                "switches": len(changes),
                "harms": len(loss),
                "repairs": gains,
                "harmed_pairs": h,
                "upper": upper(h, 32, 0.05 / len(COSTS)),
                "net": gains - len(loss),
            }
        )
    keep = [r for r in threshold if r["upper"] <= 0.20 and r["net"] > 0]
    return max(keep, key=lambda r: (r["net"], r["cost"]))[
        "cost"
    ] if keep else None, threshold


def report(rows):
    out = {
        "n": len(rows),
        "pairs": len({r["observed_pair"] for r in rows}),
        "parent_blocks": len({r["pair"] for r in rows}),
        "slots": sum(len(r["keys"]) for r in rows),
        "distinct": len({s for r in rows for s in r["keys"]}),
    }
    for key in [
        "supported",
        "offered",
        "selected",
        "passive",
        "full",
        "core_return",
        "rejected",
        "unrouted",
        "switched",
        "switch_errors",
        "invented",
        "polarity_errors",
        "issued",
    ]:
        out[key] = sum(int(r[key]) for r in rows)
    out["conditional_error"] = (
        out["switch_errors"] / out["switched"] if out["switched"] else None
    )
    out["return_interval"] = estimate(
        [int(r["full"]) for r in rows], [r["pair"] for r in rows]
    )
    if not all(r["independent_blocks"] for r in rows):
        out["return_interval"] = None
    return out


def assemble(data, labels, lookup):
    passes = recount(data["support"])
    if data["queries"] != [r["report"] for r in labels]:
        raise ValueError("query drift")
    if list(map(bool, data["orders"])) != list(map(bool, passes["no_filter"])):
        raise ValueError("route mismatch")
    bank = data["delivery"]
    expected = set()
    rows = []
    for case, entry, accepted in zip(
        labels, data["orders"], passes["inventory"], strict=True
    ):
        g = case["fact"]
        supported = representable(g)
        out = {
            "kind": case["kind"],
            "pair": case["pair"],
            "group": case["group"],
            "p": None,
            "expand": False,
        }
        if entry:
            check(entry)
            out.update(
                p=entry["p"],
                expand=expand(entry["menu"], entry["differences"][0][:9], lookup),
            )
        for arm in ("nine", "wide", "other", "filtered", "filtered_other"):
            reject = arm.startswith("filtered") and not accepted
            changed = arm.endswith("other") and out["p"] is not None and not reject
            frame = passive = final = None
            m = []
            if entry and not reject:
                m = entry["alt"] if changed else entry["menu"]
                if arm == "nine":
                    m = m[:9]
                caption = m[
                    entry["other" if changed else "nine" if arm == "nine" else "wide"]
                ]
                expected.add(caption)
                frame = parse(caption)
                passive, final = delivered(bank[caption], frame)
            out[arm] = {
                "pair": case["pair"],
                "keys": m,
                "observed_pair": dyad(g),
                "independent_blocks": case["kind"] in ("known", "novel"),
                "supported": supported,
                "offered": any(parse(s) == g for s in m),
                "selected": frame == g,
                "passive": passive == g,
                "full": final == g,
                "core_return": final == {k: g[k] for k in FIELDS},
                "rejected": bool(reject),
                "unrouted": entry is None,
                "issued": final is not None,
                "switched": changed,
                "switch_errors": changed and final != g,
                "invented": final is not None
                and any(
                    g[k] not in v and final[k] in v
                    for k, v in zip(FIELDS, VALUES[:6], strict=True)
                ),
                "polarity_errors": final is not None
                and g["negative"] != final["negative"],
            }
        rows.append(out)
    if expected != set(bank):
        raise ValueError("delivery drift")
    return rows


def evaluate(rows, c):
    runs = {k: [r[k] for r in rows] for k in ("nine", "wide", "filtered")}
    runs["selective"] = [r["wide" if r["expand"] else "nine"] for r in rows]
    for name, cost in [("event", 2), ("screened", c)]:
        runs[name] = [r["other" if gate(r["p"], cost) else "wide"] for r in rows]
        runs[name + "_inventory"] = [
            r["filtered_other" if gate(r["p"], cost) else "filtered"] for r in rows
        ]
    return {
        "metrics": {k: report(v) for k, v in runs.items()},
        "contrasts": {
            a + "_vs_" + b: comparison(runs[a], runs[b])
            for a, b in [
                ("selective", "wide"),
                ("nine", "wide"),
                ("selective", "nine"),
                ("event", "wide"),
                ("screened", "wide"),
                ("screened", "event"),
                ("filtered", "wide"),
            ]
        },
    }


def history():
    historical = load(TRIAL / "preservation.json")
    s = summary(historical["raw"])
    if s != historical["results"]:
        raise ValueError("preservation drift")
    prior = load(ROOT.parent / "q65e/results.json")["counts"]["open"]["whole"]
    oov = load(TRIAL / "open-gold.json")
    inventory = recount(load(TRIAL / "support.json"))
    return {
        "preservation": {
            k: v["inventory_and_count"]["decisions"] for k, v in s.items()
        },
        "q65e": {k: prior[k] for k in ("stock", "nine", "q65e")},
        "open_cases": {
            kind: {
                rule: sum(
                    ok and r["kind"] == kind
                    for r, ok in zip(oov, vals[5120:], strict=True)
                )
                for rule, vals in inventory.items()
            }
            for kind in sorted({r["kind"] for r in oov})
        },
    }


def study(transfer=False):
    if transfer:
        from q66d_transfer import challenge

        labels = challenge()
        if labels != load(ROOT / "transfer-panel.json"):
            raise ValueError("supplemental labels")
        data = load(ROOT / "transfer-receipts.json")
        from q66c_scenarios import train

        groups = [{dyad(r["fact"]) for r in train()}] + [
            {
                dyad(r["fact"])
                for r in labels
                if r["group"] == g and r["kind"] == "known"
            }
            for g in ("calibration", "evaluation")
        ]
        if len(set.union(*groups)) != 120 or list(map(len, groups)) != [56, 32, 32]:
            raise ValueError("pair reuse in refit")
        rows = assemble(data, labels, cuts())
        cal = [r for r in rows if r["group"] == "calibration"]
        test = [r for r in rows if r["group"] == "evaluation" and r["kind"] == "known"]
        cost, grid = calibrate(cal)
        return {
            "cost": cost,
            "calibration": grid,
            "expansions": [i for i, r in enumerate(rows) if r["expand"]],
            "panels": {
                "known": evaluate(test, cost),
                "number": evaluate([r for i, r in enumerate(test) if i % 4 < 2], cost),
                "plain": evaluate([r for i, r in enumerate(test) if i % 4 >= 2], cost),
                "novel": evaluate([r for r in rows if r["kind"] == "novel"], cost),
            },
        }

    labels = panel()
    if labels != load(ROOT / "routing-panel.json"):
        raise ValueError("panel drift")
    data = load(ROOT / "routing-receipts.json")
    rows = assemble(data, labels, cuts())
    cal = [r for r in rows if r["group"] == "calibration"]
    test = [r for r in rows if r["group"] == "evaluation"]
    if not {r["pair"] for r in cal}.isdisjoint(r["pair"] for r in test):
        raise ValueError("shared pairs")
    cost, grid = calibrate(cal)
    groups = {
        k: [r for r in test if r["kind"] == k]
        for k in sorted({r["kind"] for r in test})
    }
    groups["unsupported"] = [r for r in test if r["kind"] != "known"]
    groups["matched"] = [r for r in test if r["kind"] == "known"][::4][:8]
    return {
        "calibration": grid,
        "cost": cost,
        "history": history(),
        "expansions": [i for i, r in enumerate(rows) if r["expand"]],
        "panels": {k: evaluate(v, cost) for k, v in groups.items()},
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--transfer", action="store_true")
    args = p.parse_args()
    result = study(args.transfer)
    file = ROOT / ("transfer.json" if args.transfer else "routing.json")
    if args.write:
        save(file, result)
    elif result != load(file):
        raise SystemExit("replay mismatch")
    print("Q66d routing verified", result["cost"])
