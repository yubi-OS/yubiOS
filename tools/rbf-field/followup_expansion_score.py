"""OMN-275. Score frozen choices, including unreachable events and transport loss."""

import gzip
import json
import math
from collections import Counter, defaultdict
from functools import cache

import numpy as np

from followup_expansion_plan import ROOT
from q53_data import load, save
from q55_freeze import digest
from q55b_generate import parse
from q65_delivery import orient
from q65_run import Q65E

ARMS = ("nine", "wide", "selective")
RESULTS = ROOT / "results.json"
TRACES = ROOT / "traces.json.gz"
OLD = Q65E.root.parent / "q66c/proposal-check.npz"
frame = cache(parse)


def decisions(record, gold, delivery):
    """Three paired arms. A receipt correct by accident is not a faithful return."""
    out = {}
    for arm in ARMS:
        paid = 0
        selected = received = final = None
        offered = False
        if record:
            acquire = arm == "wide" or (
                arm == "selective"
                and record["rule"] in ("competition", "unsupported", "one_sided")
            )
            paid = 29 if acquire else 9
            m = record["menu"]
            j = record["wide" if acquire else "nine"]
            if not 0 <= j < paid or len(m) != 29:
                raise ValueError("choice outside purchased menu")
            offered = any(frame(t) == gold for t in m[:paid])
            selected = frame(m[j])
            received, final = delivery[m[j]]
        out[arm] = {
            "offered": offered,
            "selected": selected == gold,
            "passive": received == gold,
            "returned": final == gold,
            "faithful": selected == gold and final == gold,
            "accidental": selected != gold and final == gold,
            "expanded": paid == 29,
            "slots": paid,
            "issued": bool(paid),
            "roles": bool(
                final
                and (final["actor"], final["recipient"])
                == (gold["actor"], gold["recipient"])
            ),
            "verb": bool(final and final["verb"] == gold["verb"]),
            "polarity": bool(final and final["negative"] == gold["negative"]),
            "out": final,
        }
    return out


def compare(a, b):
    """Change from a to b, keeping all rows in the paired comparison."""
    if len(a) != len(b):
        raise ValueError("unpaired rows")
    out = {}
    for key in (
        "offered",
        "selected",
        "faithful",
        "returned",
        "roles",
        "verb",
        "polarity",
    ):
        repairs = sum(not x[key] and y[key] for x, y in zip(a, b, strict=True))
        harms = sum(x[key] and not y[key] for x, y in zip(a, b, strict=True))
        out[key] = {"repairs": repairs, "harms": harms}
    out["newly_supported_wins"] = sum(
        not x["offered"] and y["faithful"] for x, y in zip(a, b, strict=True)
    )
    out["changed_output"] = sum(x["out"] != y["out"] for x, y in zip(a, b, strict=True))
    return out


def efficiency(d):
    extra = 29 * d["issued"]
    d["with_second"] = d["slots"] + extra
    for key in ("slots", "with_second"):
        d["faithful_per_1000_" + key] = (
            round(1000 * d["faithful"] / d[key], 6) if d[key] else None
        )


def group(rows):
    result = {"n": len(rows)}
    by_arm = {a: [r[a] for r in rows] for a in ARMS}
    for arm, values in by_arm.items():
        counts = {k: sum(r[k] for r in values) for k in values[0] if k != "out"}
        if not (
            counts["faithful"] <= counts["selected"] <= counts["offered"]
            and counts["returned"] == counts["faithful"] + counts["accidental"]
        ):
            raise ValueError("inconsistent reachability or transmission")
        result[arm] = counts
    narrow, wide, sel = (result[a] for a in ARMS)
    n, k = sel["issued"], sel["expanded"]
    # The expectation conditions on the actual number of routed rows and expansions.
    rand = {
        key: (narrow[key] + k * (wide[key] - narrow[key]) / n if n else 0)
        for key in narrow
    }
    if rand["slots"] != sel["slots"] or sel["slots"] != 9 * n + 20 * k:
        raise ValueError("cost mismatch")
    result["random_expected"] = rand
    # Fixed-menu conditional retention buys every extension, then uses the same decision.
    result["fixed_retention"] = dict(sel, slots=wide["slots"], expanded=n)
    for arm in (*ARMS, "fixed_retention", "random_expected"):
        efficiency(result[arm])
    for base, arm in (("nine", "wide"), ("nine", "selective"), ("wide", "selective")):
        result[base + "_to_" + arm] = compare(by_arm[base], by_arm[arm])
    return result


def score(rows, orders, delivery):
    groups = defaultdict(list)
    edits = {}
    reasons = Counter()
    for r, record in zip(rows, orders, strict=True):
        reason = record["rule"] if record else "unrouted"
        reasons[reason] += 1
        data = decisions(record, r["fact"], delivery)
        kind = "clean" if r["view"] == "clean" else "competing"
        for label in [
            "all",
            kind,
            r["family"] + "_" + kind,
            "form_" + str(r["form"]) + "_" + kind,
        ]:
            groups[label].append(data)
        if kind == "competing":
            k = (
                r["family"],
                r["block"],
                r["form"],
                r["fact"]["actor"],
                r["fact"]["negative"],
            )
            views = edits.setdefault(k, {})
            if r["view"] in views:
                raise ValueError("duplicate cue view")
            views[r["view"]] = data
    results = {k: group(v) for k, v in sorted(groups.items())}
    results["routes"] = dict(reasons)
    results["cue_pairs"] = {
        a: compare(
            [v["neutral"][a] for v in edits.values()],
            [v["cue"][a] for v in edits.values()],
        )
        for a in ARMS
    }
    results["cue_pairs"]["n"] = len(edits)
    return results


def historical(reader, bank, prior, back, select_prefix):
    """Verify archived Q65e offers, choices and receipts. Only the gate is new."""
    rows, sources, menus, caps, _, picks = prior
    with np.load(OLD, allow_pickle=False) as sealed:
        ix = {int(i): (int(n), int(w)) for i, n, w in sealed["positions"]}
        delivery = {}
        for (key, j), margin in zip(sealed["returns"], sealed["passive"], strict=True):
            s = caps[key]
            f = frame(s)
            if margin == 0:
                raise ValueError("ambiguous archived sender")
            names = sorted([f["actor"], f["recipient"]])
            delivery[s] = orient(f, names[int(margin < 0)]), frame(back[s][j])
    orders = []
    old = []
    for i, r in enumerate(rows):
        if r["type"] not in ("request", "agenda"):
            continue
        old.append(
            {
                "family": r["type"],
                "block": r["block"],
                "form": r["form"],
                "view": r["view"],
                "fact": r["facts"][0],
            }
        )
        h = digest(r["text"])
        m = [caps[k] for k in menus[h]]
        if not m:
            if i in ix or picks[h]:
                raise ValueError("route drift")
            orders.append(None)
            continue
        n, reason = select_prefix(reader, sources[r["text"]], m[:9], bank)
        w = picks[h][Q65E.arms.index("q65e")]
        if ix[i] != (n, w):
            raise ValueError("archived selection drift")
        orders.append({"rule": reason, "nine": n, "wide": w, "menu": m})
    result = score(old, orders, delivery)
    for group_name, ref in (("competing", (722, 878)), ("clean", (490, 497))):
        if tuple(result[group_name][a]["returned"] for a in ("nine", "wide")) != ref:
            raise ValueError("Q65e aggregate drift")
    if result["competing"]["wide"]["passive"] != 874:
        raise ValueError("passive reconstruction drift")
    result["rules"] = [r["rule"] if r else None for r in orders]
    return result


def promotion(fresh, prior):
    checks = {}
    for name, result in (("fresh", fresh), ("Q65e", prior)):
        for family in ("request", "agenda"):
            for kind in ("clean", "competing"):
                key = family + "_" + kind
                g = result[key]
                checks[name + "_" + key] = (
                    g["selective"]["returned"] - g["wide"]["returned"]
                )
    return {
        "differences": checks,
        "nonnegative": all(x >= 0 for x in checks.values()),
        "full_Q65e_trial": False,
        "change_default": False,
    }


def calculate(traces, root=ROOT):
    delivery = {}
    for s, r in traces["delivery"].items():
        final = frame(r["menu"][r["pick"]]) if r["menu"] else None
        delivery[s] = orient(frame(s), r["sender"]), final
    return score(load(root / "panel.json"), traces["orders"], delivery)


def check_trace(a, b):
    """Allow float64 accumulation differences, require exact choices and text."""
    if type(a) is not type(b):
        raise ValueError("receipt type drift")
    if isinstance(a, dict):
        if a.keys() != b.keys():
            raise ValueError("receipt keys drift")
        for k in a:
            check_trace(a[k], b[k])
    elif isinstance(a, list):
        for x, y in zip(a, b, strict=True):
            check_trace(x, y)
    elif isinstance(a, float):
        if not math.isclose(a, b, rel_tol=0, abs_tol=1e-12):
            raise ValueError("score drift")
    elif a != b:
        raise ValueError("receipt drift")


def evaluate(args, reader, bank, prior, back, traces, select_prefix, root, development):
    fresh = calculate(traces, root)
    original = historical(reader, bank, prior, back, select_prefix)
    result = {
        "fresh": fresh,
        "original": original,
        "preservation": promotion(fresh, original),
    }
    if args.paired:
        old_gate = [
            dict(r, rule="retain") if r and r["rule"] == "one_sided" else r
            for r in traces["orders"]
        ]
        result["first_rule_on_fresh"] = calculate(dict(traces, orders=old_gate), root)
        result["revised_on_development"] = calculate(development)
        result["development_routes"] = [
            r["rule"] if r else None for r in development["orders"]
        ]
    output = root / RESULTS.name
    trace = root / TRACES.name
    if args.write:
        save(output, result)
        blob = json.dumps(traces, allow_nan=False, separators=(",", ":")).encode()
        trace.write_bytes(gzip.compress(blob, mtime=0))
    else:
        if result != load(output):
            raise ValueError("score drift")
        check_trace(traces, json.loads(gzip.decompress(trace.read_bytes())))
    for label, g in (("fresh", fresh), ("Q65e", original)):
        print(
            label,
            g["routes"],
            {
                k: [g[k][a]["returned"] for a in (*ARMS, "random_expected")]
                for k in ("all", "clean", "competing")
            },
        )
    print(result["preservation"])
