"""Exploratory, outcome-blind width routing on public Q66c and Q66b receipts."""

import argparse
from collections import Counter
from functools import lru_cache

import numpy as np
from q53_data import load, save, sha
from q55b_generate import parse
from q66_switch_run import orient
from q66c_measure import FIELDS, delivered, paired
from q66c_scenarios import TRIAL


def verb_gap(prefix):
    """Remove the archived common origin *before* handing values to the gate."""
    a = np.asarray(prefix, dtype=float)
    if a.ndim != 2 or a.shape[1] != 9 or not np.isfinite(a).all():
        raise ValueError("expected nine finite offsets per row")
    return np.round(a[:, 0] - a[:, 6], 12)


def route(gaps, dyads):
    """Only prefix gaps and unordered participant pairs enter calibration."""
    values = np.abs(np.asarray(gaps, dtype=float))
    if values.shape != (len(dyads),) or not np.isfinite(values).all():
        raise ValueError("one finite gap per dyad observation required")
    pairs = [tuple(sorted(p)) for p in dyads]
    if not pairs or any(len(set(p)) != 2 or len(p) != 2 for p in pairs):
        raise ValueError("invalid participant pair")
    cuts = {}
    folds = []
    for p in sorted(set(pairs)):
        disjoint = set(p).isdisjoint
        training = values[[disjoint(q) for q in pairs]]
        if not training.size:
            raise ValueError("no disjoint calibration rows")
        cuts[p] = float(np.quantile(training, 0.25, method="lower"))
        folds.append({"pair": list(p), "rows": len(training), "cut": cuts[p]})
    return values < [cuts[p] for p in pairs], folds


def menus(path, older):
    """Reconcile archived positions. Return the Q65e alternatives on a shared menu."""
    if older:
        rows = load(path / "vector-rows.json")
        with np.load(path / "offer-differences.npz", allow_pickle=False) as archive:
            offsets = archive["original"]
        for i, row in enumerate(rows):
            menu, _, pos, choices = row[7:]
            nine, wide = pos[2:4]
            if [menu[nine], menu[wide]] != choices[2:4] or offsets[i, wide] != 0:
                raise ValueError("Q66b choice or reference drift")
            yield menu, nine, wide, offsets[i]
    else:
        rows = load(path / "orders.json")[:5120]
        with np.load(path / "differences.npz", allow_pickle=False) as archive:
            offsets = archive["direct"]
        for mapping, entries, *_ in rows:
            _, ref, _, r = entries[0]
            if not 0 <= r < len(offsets) or not 0 <= ref < 29 or offsets[r, ref] != 0:
                raise ValueError("Q66c native reference drift")
            menu, wide, nine, idx = entries[mapping[-1]]
            if not 0 <= idx < len(offsets):
                raise ValueError("invalid offset row")
            yield menu, nine, wide, offsets[idx]


def changes(a, b, gold):
    """Cases a gets right and b gets wrong, grouped by b's wrong fields."""
    return dict(
        Counter(
            "+".join(k for k in FIELDS if y[k] != g[k]) if y else "absent"
            for x, y, g in zip(a, b, gold, strict=True)
            if x == g and y != g
        )
    )


def contrast(a, b, gold):
    aa = [x == g for x, g in zip(a, gold, strict=True)]
    bb = [y == g for y, g in zip(b, gold, strict=True)]
    if len(gold) == 5120:
        result = paired(aa, bb)
    else:
        from q66b_score import paired as previous

        s = previous(aa, bb)
        result = {
            "repairs": s["fixed"],
            "losses": s["broken"],
            "delta": s["gain"],
            # A zero dyad sum can leave a float64 residue (2.88e-19).
            "lower": 0.0 if abs(s["lower"]) < 1e-15 else s["lower"],
            "better_blocks": s["dyads_up"],
            "worse_blocks": s["dyads_down"],
        }
    return {
        **result,
        "repairs_by_field": changes(a, b, gold),
        "losses_by_field": changes(b, a, gold),
    }


def panel(path, older=False):
    inputs = (
        [
            "vector-rows.json",
            "offer-differences.npz",
            "trial-labels.json",
            "returned.json",
        ]
        if older
        else ["orders.json", "differences.npz", "reports-gold.json", "delivery.json"]
    )
    words = load(path / "captions.json")

    @lru_cache(None)
    def frame(i):
        f = parse(words[i])
        if not f:
            raise ValueError("unparseable caption")
        return f

    rows = list(menus(path, older))
    size = 48 if older else 80
    if len(rows) != size * 64:
        raise ValueError("panel length")
    pairs = []
    for menu, nine, wide, s in rows:
        if (
            len(menu) != 29
            or len(set(menu)) != 29
            or min(menu) < 0
            or max(menu) >= len(words)
            or not 0 <= nine < 9
            or not 0 <= wide < 29
            or len(s) != 29
            or not np.isfinite(s).all()
        ):
            raise ValueError("invalid menu or offset")
        a, b = frame(menu[0]), frame(menu[6])
        if [k for k in FIELDS if a[k] != b[k]] != ["verb"]:
            raise ValueError("positions 0 and 6 must isolate the verb")
        pairs.append(tuple(sorted((a["actor"], a["recipient"]))))
    # Neither native nor event winners are passed through. References cancel.
    gaps = verb_gap([r[3][:9] for r in rows])
    expand, folds = route(gaps, pairs)

    labels = load(path / inputs[2])
    receipts = load(path / inputs[3])
    gold = [r["fact"] for r in labels]
    if len(folds) != 64 or any(
        r["block"] != i // size or pairs[i] != pairs[size * (i // size)]
        for i, r in enumerate(labels)
    ):
        raise ValueError("cluster layout")

    @lru_cache(None)
    def receipt(key):
        if not older:
            return delivered(receipts[str(key)], frame(key))
        sender, _, back, _ = receipts[str(key)]
        return orient(frame(key), sender), parse(back[3]) if back[3] else None

    metrics, returned, direct, support = {}, {}, {}, {}
    for arm, action in (
        ("nine", np.zeros_like(expand)),
        ("wide", np.ones_like(expand)),
        ("select", expand),
    ):
        paid = set()
        ids = []
        offered = []
        for (menu, n, w, _), big, g in zip(rows, action, gold, strict=True):
            keys = menu[: 29 if big else 9]
            paid.update(keys)
            ids.append(menu[w if big else n])
            offered.append(any(frame(key) == g for key in keys))
        support[arm] = np.array(offered)
        direct[arm] = [frame(k) for k in ids]
        passive, final = zip(*(receipt(k) for k in ids), strict=True)
        returned[arm] = final
        metrics[arm] = {
            "expansions": int(action.sum()),
            "slots": 9 * len(rows) + 20 * int(action.sum()),
            "unique_keys": len(paid),
            "offered": sum(offered),
            "direct": sum(x == g for x, g in zip(direct[arm], gold, strict=True)),
            "passive": sum(x == g for x, g in zip(passive, gold, strict=True)),
            "delivered": sum(x == g for x, g in zip(final, gold, strict=True)),
            "delivered_fields": {
                k: sum(
                    x is not None and x[k] == g[k]
                    for x, g in zip(final, gold, strict=True)
                )
                for k in FIELDS
            },
        }

    newly = ~support["nine"] & support["wide"]
    won = np.array(
        [
            w == g and n != g
            for n, w, g in zip(direct["nine"], direct["wide"], gold, strict=True)
        ]
    )
    verb = np.array(
        [
            n is not None and [k for k in FIELDS if n[k] != g[k]] == ["verb"]
            for n, g in zip(direct["nine"], gold, strict=True)
        ]
    )
    pairs_to_test = [("nine", "wide"), ("select", "nine"), ("select", "wide")]
    contrasts = {
        f"{a}_vs_{b}": contrast(returned[a], returned[b], gold)
        for a, b in pairs_to_test
    }
    audit = {
        "newly_available": int(newly.sum()),
        "recovered_new": int((newly & won).sum()),
        "wide_only_correct_on_old_support": int((~newly & won).sum()),
        "wide_used_added_position": sum(w >= 9 for _, _, w, _ in rows),
        "different_position": sum(w != n for _, n, w, _ in rows),
        "different_fact": sum(
            x != y for x, y in zip(direct["nine"], direct["wide"], strict=True)
        ),
    }
    repairs = changes(direct["nine"], direct["wide"], gold)
    losses = changes(direct["wide"], direct["nine"], gold)
    if not older:
        inputs.append("budget.json")
        old = load(path / "budget.json")
        if (
            audit != old["direct"]
            or repairs != old["nine_repairs_by_wrong_field"]
            or losses != old["nine_losses_by_wrong_field"]
            or any(
                contrasts["nine_vs_wide"][k] != v
                for k, v in old["delivered_nine_vs_wide"].items()
            )
        ):
            raise ValueError("historical budget drift")
    # Exact expected total for uniform routing without replacement at the same slot cost.
    n = metrics["nine"]["delivered"]
    w = metrics["wide"]["delivered"]
    return {
        "uniform_expected_delivered": n + (w - n) * int(expand.sum()) / len(rows),
        "rows": len(rows),
        "inputs": {k: sha(path / k) for k in inputs + ["captions.json"]},
        "direct": audit,
        "nine_repairs_by_wrong_field": repairs,
        "nine_losses_by_wrong_field": losses,
        "recovered_new_with_only_verb_wrong_at_nine": int((newly & won & verb).sum()),
        "selective_recovered_new": int((newly & won & expand).sum()),
        "metrics": metrics,
        "delivered": contrasts,
        "folds": folds,
        "expanded_indices": np.flatnonzero(expand).tolist(),
    }


def audit():
    return {
        "q66c": panel(TRIAL),
        "q66b": panel(TRIAL.parent.parent / "q66b", older=True),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    out = TRIAL.parent / "width-audit.json"
    results = audit()
    if args.write:
        save(out, results)
    elif results != load(out):
        raise ValueError("width audit drift")
    for label, data in results.items():
        print(label, data["metrics"], data["delivered"])
