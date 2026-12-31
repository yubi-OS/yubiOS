"""Post-freeze diagnostic. Isolates the five nuisance-number gate features."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q65_panel import signature
from q66_switch import matrix
from q66_switch_run import head, probabilities
from q66b_vectors import training
from q66c_event import Event, comparison, original, predict, regression
from q66c_keys import sealed
from q66c_measure import paired
from q66c_scenarios import TRIAL, train
from q66c_score import switch
from q66c_switch import previous_rows


def prepare(work, weights, prior, primary):
    reader = Event(weights)
    sealed(prior, "train")
    if sha(work / "learn.f32") != reader.meta["learn"]:
        raise ValueError("new training stream changed")
    learn, dates = train(), training()
    archive, ref = previous_rows(primary)
    x = unit(
        np.vstack(
            [
                matrix(work / "learn.f32", len(learn)),
                matrix(prior / "train.f32", len(dates)),
                archive,
            ]
        )
    )
    facts = [r["fact"] for r in learn + dates] + ref

    def dyad(f):
        return tuple(sorted((f["actor"], f["recipient"])))

    labels = np.asarray([r["count"] - 2 for r in facts])
    y = np.eye(10)[labels]
    folds = np.array([int(digest(" ".join(dyad(r)))[:8], 16) % 5 for r in facts])
    oof = np.zeros_like(y)
    for k in range(5):
        test = folds == k
        oof[test] = predict(x[test], regression(x[~test], y[~test]))
    reduced = regression(x, y)
    err = float(np.max(np.abs(reduced - reader.beta[:, :10])))
    if err > 1e-10:
        raise ValueError("count columns not separable")
    a, b, z = comparison(original(x, reader.base), np.hstack([oof, np.zeros_like(oof)]))
    w = reader.base.router
    route = ((x - w["mean"]) @ w["weights"] + w["offset"]).argmax(1) == 0
    use = route & (a != b)
    classes = 2 * (a == labels).astype(int) + (b == labels).astype(int)
    if np.bincount(classes[use], minlength=3).tolist() != reader.meta["classes"]:
        raise ValueError("fold drift")
    model = head(z[use, :10], classes[use])
    q = unit(matrix(work / "reports.f32", 5120))
    old, new, z = comparison(original(q, reader.base), predict(q, reader.beta))
    p = probabilities(model, z[:, :10])
    cases = [r["fact"] for r in load(TRIAL / "reports-gold.json")]
    overlaps = {}
    for name, group in (
        ("learn", facts[: len(learn)]),
        ("dates", facts[len(learn) : -len(ref)]),
        ("primary", ref),
        ("all", facts),
    ):
        overlaps[name] = {
            "dyads": len(set(map(dyad, cases)) & set(map(dyad, group))),
            "facts": len(set(map(signature, cases)) & set(map(signature, group))),
        }
    record = {
        "model": model,
        "overlap": overlaps,
        "largest_coefficient_difference": err,
        "rows": [
            row.tolist() if i != j else None
            for i, j, row in zip(old, new, p, strict=True)
        ],
    }
    save(work / "ablation.json", record)
    print(overlaps, err)


def compare(folder):
    diag = load(folder / "ablation.json")
    orders = load(folder / "orders.json")[:5120]
    captions = load(folder / "captions.json")
    receipt = load(folder / "delivery.json")
    target = load(TRIAL / "reports-gold.json")
    full = []
    reduced = []
    stats = Counter()
    for r, row, prob in zip(target, orders, diag["rows"], strict=True):
        if not row:
            full.append(False)
            reduced.append(False)
            continue
        mapping, choices, _, p, _ = row
        if (p is None) != (prob is None):
            raise ValueError("disagreement drift")
        unmasked = mapping[5]
        masked = mapping[4 if switch(prob) else 0]
        stats["changed"] += unmasked != masked
        for label, selected, dst in (
            ("full", unmasked, full),
            ("reduced", masked, reduced),
        ):
            ids, pos, _, _ = choices[selected]
            idx = ids[pos]
            val = parse(captions[idx])
            stats[label + "_count"] += val["count"] == r["fact"]["count"]
            _, _, m, j, _, _ = receipt[str(idx)]
            dst.append(bool(m) and parse(m[j]) == r["fact"])
    return {
        "stats": stats,
        "full": sum(full),
        "reduced": sum(reduced),
        "effect": paired(full, reduced),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit", nargs=4, type=Path)
    parser.add_argument("--score", type=Path)
    args = parser.parse_args()
    if args.fit:
        prepare(*args.fit)
    else:
        result = compare(args.score or TRIAL)
        if args.score:
            save(args.score / "ablation-results.json", result)
        elif result != load(TRIAL / "ablation-results.json"):
            raise ValueError("ablation drift")
        print(result)
