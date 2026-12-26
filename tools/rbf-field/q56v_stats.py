"""Paired estimates and order contrasts. Resample name pairs, never individual variants."""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q55_frames import FIELDS
from q55_freeze import digest
from q55b_generate import parse
from q56v_acquire import Q56, D
from q56v_mutex import key
from q56v_read import ARMS, group_name, order

SEED = 5607
DRAWS = 10000


def interval(estimate, reps):
    return {
        "estimate": float(estimate),
        "interval": np.quantile(reps, [0.025, 0.975]).tolist(),
    }


def clustered(rows, values):
    groups = sorted({r["group"] for r in rows})
    ids = [groups.index(r["group"]) for r in rows]
    counts = np.bincount(ids)
    sums = np.bincount(ids, weights=values)
    draws = np.random.default_rng(SEED).integers(len(groups), size=(DRAWS, len(groups)))
    return sums[draws].sum(1) / counts[draws].sum(1)


def paired(rows, after, before):
    delta = after.astype(int) - before.astype(int)
    return {
        **interval(delta.mean(), clustered(rows, delta)),
        "fixed": int((delta > 0).sum()),
        "broken": int((delta < 0).sum()),
    }


def flags(rows, arm):
    frames = [parse(r[arm]) for r in rows]
    gold = [r["gold"] for r in rows]
    return {
        "roles": np.array(
            [
                p is not None and key(p) == key(t)
                for p, t in zip(frames, gold, strict=True)
            ]
        ),
        "frame": np.array([p == t for p, t in zip(frames, gold, strict=True)]),
    }


def panel(rows):
    scores = {
        "n": len(rows),
        "groups": len({r["group"] for r in rows}),
        "available": sum(r["available"] for r in rows),
        "routes": dict(Counter(r["route"] for r in rows)),
    }
    ok = {}
    for arm in ARMS:
        ok[arm] = flags(rows, arm)
        frames = [parse(r[arm]) for r in rows]
        scores[arm] = {
            "exact_text": sum(r[arm] == r["text"] for r in rows),
            "fields": {
                name: sum(
                    f is not None and f[name] == r["gold"][name]
                    for f, r in zip(frames, rows, strict=True)
                )
                for name in FIELDS
            },
            "swaps": sum(
                f is not None and key(f) == key(r["gold"])[::-1]
                for f, r in zip(frames, rows, strict=True)
            ),
            **{k: int(v.sum()) for k, v in ok[arm].items()},
        }
    for arm, control in [("q56", "cosine"), ("q56", "no_voice"), ("hard", "q56")]:
        scores[arm + "_vs_" + control] = {
            k: paired(rows, v, ok[control][k]) for k, v in ok[arm].items()
        }
    scores["rates"] = {
        k: interval(v.mean(), clustered(rows, v)) for k, v in ok["q56"].items()
    }
    scores["offered_missed"] = scores["available"] - scores["q56"]["frame"]
    scores["absent"] = scores["n"] - scores["available"]
    return scores


def order_contrast(rows):
    split = {}
    # In the prose sample, one order per name pair. In the factorial, both.
    sets = [
        {r["group"] for r in rows if r["order"] == name}
        for name in ("actor_first", "recipient_first")
    ]
    if sets[0] != sets[1] and sets[0] & sets[1]:
        raise ValueError("incomplete crossing")
    rng = np.random.default_rng(SEED)
    draws = None
    for name in ("actor_first", "recipient_first"):
        subset = [r for r in rows if r["order"] == name]
        groups = sorted({r["group"] for r in subset})
        idx = [groups.index(r["group"]) for r in subset]
        values = flags(subset, "q56")["roles"].astype(int) - flags(subset, "cosine")[
            "roles"
        ].astype(int)
        if draws is None or sets[0] != sets[1]:
            draws = rng.integers(len(groups), size=(DRAWS, len(groups)))
        reps = np.bincount(idx, weights=values)[draws].sum(1) / np.bincount(idx)[
            draws
        ].sum(1)
        split[name] = (values.mean(), reps)
    a, x = split["actor_first"]
    b, y = split["recipient_first"]
    return interval(b - a, y - x)


def historical_change(rows):
    old = [r for r in load(Q56 / "rows.json") if r["panel"] == "fresh"]
    for r in old:
        r["group"] = group_name(r["gold"])
    if {r["group"] for r in rows} != {r["group"] for r in old}:
        raise ValueError("name pairs")
    result = {}
    for metric, expected in (("roles", 89), ("frame", 85)):
        a = flags(old, "q56")[metric]
        b = flags(rows, "q56")[metric]
        if int(a.sum()) != expected:
            raise ValueError("historical benchmark")
        # Sorted group names and seed agree, so each replicate uses the same
        # group multiplicities in both panels despite unequal row counts.
        result[metric] = interval(
            b.mean() - a.mean(), clustered(rows, b) - clustered(old, a)
        )
    return result


def selective(rows):
    y = flags(rows, "q56")

    def tally(ix):
        out = {"accepted": len(ix), "deferred": len(rows) - len(ix)}
        for k, values in y.items():
            right = int(values[ix].sum())
            out[k] = {
                "correct": right,
                "errors": len(ix) - right,
                "correct_deferred": int(values.sum() - right),
            }
        return out

    def top(field, n):
        return sorted(
            range(len(rows)),
            key=lambda i: (
                -rows[i][field] if rows[i][field] is not None else np.inf,
                digest(rows[i]["text"]),
            ),
        )[:n]

    agree = [i for i, r in enumerate(rows) if r["agree"]]
    n = round(0.8 * len(rows))
    return {
        "all": tally(list(range(len(rows)))),
        "agree": tally(agree),
        "cosine_at_agree": tally(top("selected_cosine", len(agree))),
        "gap_at_agree": tally(top("gap", len(agree))),
        "gap_at_80": tally(top("gap", n)),
        "cosine_at_80": tally(top("selected_cosine", n)),
    }


def report(dest):
    if sha(dest / "rows.json") != sha(D / "rows.json"):
        raise ValueError("changed rows")
    data = load(dest / "rows.json")
    primary = [r for r in data if r["panel"] == "primary"]
    factorial = [r for r in data if r["panel"] == "factor"]
    out = {}
    for name, rows in [("primary", primary), ("factor", factorial)]:
        if any(order(r["text"], r["gold"]) != r["order"] for r in rows):
            raise ValueError("order")
        result = panel(rows)
        for kind in ("actor_first", "recipient_first"):
            result[kind] = panel([r for r in rows if r["order"] == kind])
        result["recipient_minus_actor_gain"] = order_contrast(rows)
        result["selective"] = selective(rows)
        out[name] = result
    out["primary"]["vs_historical"] = historical_change(primary)
    for voice in ("active", "passive"):
        subset = [r for r in factorial if r["voice"] == voice]
        row = panel(subset)
        row["recipient_minus_actor_gain"] = order_contrast(subset)
        for kind in ("actor_first", "recipient_first"):
            row[kind] = panel([r for r in subset if r["order"] == kind])
        out["factor"][voice] = row
    p = out["primary"]
    out["checks"] = {
        "both_gains": all(s["estimate"] > 0 for s in p["q56_vs_cosine"].values()),
        "both_lower_bounds_positive": all(
            s["interval"][0] > 0 for s in p["q56_vs_cosine"].values()
        ),
        "stable_fields": all(
            p["q56"]["fields"][k] >= p["cosine"]["fields"][k]
            for k in ("count", "item", "negative")
        ),
        "transfer_target": p["q56"]["frame"] >= 0.75 * p["n"],
    }
    save(dest / "results.json", out)


if __name__ == "__main__":
    report(Path(sys.argv[1]))
