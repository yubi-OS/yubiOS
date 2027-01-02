"""Exploratory deferral. Transfer two label-free thresholds from the old 96 observations."""

import sys
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import parse
from q56_acquire import fresh
from q56v_acquire import Q56, D, verify
from q56v_mutex import choose_one
from q56v_stats import flags


def thresholds(weights, prior):
    model = verify(weights)
    src, cache, groups, seal = fresh(prior)
    if seal != load(Q56 / "new-lock.json"):
        raise ValueError("old inputs changed")
    metrics = {"gap": [], "selected_cosine": []}
    for text, row in src.items():
        g = groups[digest(text)]
        v = np.stack([cache[o["text"]] for o in g["options"]])
        p = choose_one(model, row, g, v)
        metrics["gap"].append(p["gap"])
        metrics["selected_cosine"].append(p["cos"][p["q56"]])
    return {name: float(np.quantile(scores, 0.2)) for name, scores in metrics.items()}


def admit(choice, cutoff):
    """Only an orientation decision. No guarantee of verb, polarity or source identity."""
    return choice["gap"] is not None and choice["gap"] >= cutoff


def run(weights, prior, dest):
    cuts = thresholds(weights, prior)
    if sha(dest / "rows.json") != sha(D / "rows.json"):
        raise ValueError("rows")
    rows = load(dest / "rows.json")
    out = {
        "cutoffs": cuts,
        "reference": "Original Q56 96, 20th percentile of gaps and selected cosine separately. Exploratory analysis after validation.",
    }
    for panel in ("primary", "factor"):
        sample = [r for r in rows if r["panel"] == panel]
        ok = flags(sample, "q56")
        stats = {}
        for name, threshold in cuts.items():
            accepted = np.array(
                [
                    admit(r, threshold) if name == "gap" else r[name] >= threshold
                    for r in sample
                ]
            )
            stats[name] = {
                "n": len(sample),
                "accepted": int(accepted.sum()),
                "correct": {m: int((accepted & v).sum()) for m, v in ok.items()},
                "deferred_correct": {
                    m: int((~accepted & v).sum()) for m, v in ok.items()
                },
                "accepted_polarity_errors": sum(
                    bool(
                        a
                        and (parse(r["q56"]) or {}).get("negative")
                        != r["gold"]["negative"]
                    )
                    for r, a in zip(sample, accepted, strict=True)
                ),
            }
        out[panel] = stats
    save(dest / "gate.json", out)
    print(out)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
