"""Exploratory comparisons at the sealed model's calibration false-link cap.

Every arm uses Q57's undirected shortlist and transitive partition solver.
The clock comparator has access only to the same purchased observations.
Thresholds are selected once before reading either evaluation wave.
"""

from collections import Counter
from itertools import combinations, pairwise
from pathlib import Path

import numpy as np
from q53_data import HERE, load, sha
from q57_decide import WAVES, options, read, vectors
from q57_gain import edge_scores, infer
from q57_partition import partition

CONTROLS = ("cosine", "type", "clock_type")


def alternatives(reports, notes, edges):
    """Lexicographic score bands. Neither direction nor polarity defines type."""
    scores = {k: {} for k in CONTROLS}
    for (i, j), edge in edges.items():
        a, b = reports[i], reports[j]
        same_type = bool(
            a["f"]
            and b["f"]
            and a["names"] == b["names"]
            and all(a["f"][k] == b["f"][k] for k in ("verb", "count", "item"))
        )
        clock = 0
        if notes[i] is not None and notes[j] is not None:
            clock = 1 if np.array_equal(notes[i][0], notes[j][0]) else -1
        s = float(np.clip(edge["sim"], -1.0, 1.0))
        scores["cosine"][i, j] = s
        scores["type"][i, j] = s + 3 * int(same_type)
        scores["clock_type"][i, j] = s + 3 * int(same_type) + 6 * clock
    return scores


def _read_pool(reports, windows, anchors, index, model, settings):
    bought, observed = options(reports, windows, anchors, index, 25)
    edges = edge_scores(reports, observed, model)
    labels = infer(
        reports, observed, model, edges, shrink=settings["shrink"], cut=settings["cut"]
    )[1]
    return labels, bought, alternatives(reports, observed, edges)


def _truth(rows):
    """Only the induced partition on identifiable reports is scored."""
    return {
        i: r["event"]
        for i, r in enumerate(rows)
        if r["family"] not in ("dispute", "hidden")
    }


def _counts(truth, labels):
    c = Counter()
    events = Counter(truth.values())
    clusters = Counter(labels[i] for i in truth)
    c["singletons"] = sum(v == 1 for v in events.values())
    c["called_singleton"] = sum(v == 1 for v in clusters.values())
    c["correct_no_match"] = sum(
        events[k] == clusters[labels[i]] == 1 for i, k in truth.items()
    )
    for i, j in combinations(truth, 2):
        real = truth[i] == truth[j]
        if labels[i] == labels[j]:
            c["true" if real else "false"] += 1
        elif real:
            c["missed"] += 1
    return c


def _metrics(c):
    def ratio(n, d):
        return n / d if d else None

    t, f, m = c["true"], c["false"], c["missed"]
    return {
        "true_pairs": t,
        "false_pairs": f,
        "missed_pairs": m,
        "precision": ratio(t, t + f),
        "recall": ratio(t, t + m),
        "correct_no_match": c["correct_no_match"],
        "actual_singletons": c["singletons"],
        "no_match_recall": ratio(c["correct_no_match"], c["singletons"]),
        "no_match_precision": ratio(c["correct_no_match"], c["called_singleton"]),
    }


def _predict(n, edges, threshold):
    return partition(n, {pair: score - threshold for pair, score in edges.items()})[0]


def _calibrate(examples, arm, cap):
    # Equally spaced thresholds within score bands plus each gap midpoint.
    # Include a no-merge end point. A tied edge by itself cannot merge.
    bands = {"cosine": (0,), "type": (0, 3), "clock_type": (-6, -3, 0, 3, 6, 9)}[arm]
    grid = {offset + v / 100 for offset in bands for v in range(-100, 101, 2)}
    grid.update((a + b) / 2 for a, b in pairwise(bands))
    grid.add(-8.0)
    best = None
    for threshold in sorted(grid, reverse=True):
        c = Counter()
        for truth, labels, scores in examples:
            trial = _predict(len(labels), scores[arm], threshold)
            c.update(_counts(truth, trial))
            if c["false"] > cap:
                break
        else:
            # No held-out labels participate in threshold selection.
            rank = (c["true"], -c["false"], threshold)
            if best is None or rank > best[0]:
                best = (rank, c)
    rank, c = best
    return rank[-1], c


def compare(root):
    """Load and recompute the sealed primary. Calibrate only the three controls."""
    root = Path(root)
    seal = load(root / "seal.json")
    for folder, hashes in ((HERE, seal["code"]), (root, seal["files"])):
        for name, h in hashes.items():
            if sha(folder / name) != h:
                raise ValueError(f"changed {name}")
    data, src, anchors, groups, picks = read(root)
    fit = load(root / "fit.json")
    model, settings = fit["model"], fit["settings"]
    sealed = load(root / "blind.json")

    def pools(wave):
        for idx, rows in enumerate(data[wave]):
            reports, windows = vectors(rows, src, anchors, groups, picks)
            labels, bought, scores = _read_pool(
                reports, windows, anchors, idx, model, settings
            )
            if wave in WAVES:
                prior = sealed[wave][idx]["info"]["gain"]
                if labels != prior["labels"] or bought != prior["bought"]:
                    raise ValueError("primary partition or purchase changed")
            yield _truth(rows), labels, scores

    calibration = list(pools("calibration"))
    primary = Counter()
    for truth, labels, _ in calibration:
        primary.update(_counts(truth, labels))
    if [primary[k] for k in ("true", "false", "missed")] != settings["links_tp_fp_fn"][
        str(settings["cut"])
    ]:
        raise ValueError("primary calibration mismatch")
    cap = primary["false"]
    thresholds = {}
    summary = {
        "calibration_false_pair_cap": cap,
        "calibration": {"primary": _metrics(primary)},
    }
    for arm in CONTROLS:
        threshold, counts = _calibrate(calibration, arm, cap)
        thresholds[arm] = threshold
        summary["calibration"][arm] = {"threshold": threshold, **_metrics(counts)}
    for wave in WAVES:
        counts = {key: Counter() for key in ("primary", *CONTROLS)}
        for truth, labels, scores in pools(wave):
            counts["primary"].update(_counts(truth, labels))
            for arm in CONTROLS:
                trial = _predict(len(labels), scores[arm], thresholds[arm])
                counts[arm].update(_counts(truth, trial))
        summary[wave] = {k: _metrics(c) for k, c in counts.items()}
    return summary
