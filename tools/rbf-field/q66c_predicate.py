"""OMN-256: rerank two archived finalists with a single paid 29-offer list."""

import argparse
from collections import Counter
from functools import lru_cache

import numpy as np
from q53_data import load, save
from q55b_generate import parse
from q66_width_audit import menus
from q66c_measure import FIELDS, TRIAL, delivered, paired
from scipy.special import expit

RESULT = TRIAL.parent / "predicate.json"


def features(a, b, n, w, offsets):
    """Positive margin favors narrow finalist a over wide teacher b."""
    d = np.asarray(offsets, dtype=float)
    if d.shape != (29,) or not np.isfinite(d).all() or not (0 <= n < 9 and 0 <= w < 29):
        raise ValueError("bad shortlist")
    if a["item"] != b["item"] or a["count"] != b["count"]:
        raise ValueError("mixed menus")
    return np.round(
        [
            d[n] - d[w],
            d[0] - d[6],
            abs(d[0] - d[6]),
            d[n] - max(d),
            d[w] - max(d),
            max(d[:9]) - max(d[9:]),
            n == 6,
            w >= 13,
            a["actor"] != b["actor"],
            a["negative"],
            b["negative"],
        ],
        12,
    )


def fit(x, y, focal):
    """Pairwise logistic ranking with optional hard teacher distillation."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if (
        x.ndim != 2
        or y.shape != (len(x),)
        or set(y) != {0, 1}
        or not np.isfinite(x).all()
    ):
        raise ValueError("expected finite decisive pairs of both classes")
    mean, sd = x.mean(0), x.std(0)
    sd[sd < 1e-9] = 1
    z = np.column_stack((np.ones(len(x)), np.clip((x - mean) / sd, -5, 5)))
    weights = 1 + float(focal) * (1 - y)
    theta = np.zeros(z.shape[1])
    for _ in range(300):
        grad = z.T @ ((expit(z @ theta) - y) * weights) / weights.sum()
        grad[1:] += 0.05 * theta[1:]
        theta -= 0.2 * grad
    return mean, sd, theta


def override(model, x):
    mean, sd, theta = model
    return bool(theta[0] + np.clip((x - mean) / sd, -5, 5) @ theta[1:] > 0)


def evidence(path):
    caps = load(path / "captions.json")

    @lru_cache(None)
    def frame(i):
        row = parse(caps[i])
        if not row:
            raise ValueError("bad caption")
        return row

    return frame


def train():
    path = TRIAL.parent.parent / "q66b"
    frame = evidence(path)
    x, y = [], []
    rows = load(path / "trial-labels.json")
    for g, (menu, n, w, d) in zip(rows, menus(path, True), strict=True):
        a, b = frame(menu[n]), frame(menu[w])
        if a["verb"] == b["verb"]:
            continue
        if (a == g["fact"]) != (b == g["fact"]):
            x.append(features(a, b, n, w, d))
            y.append(int(a == g["fact"]))
    return {
        "panel": len(rows),
        "decisive": len(y),
        "narrow": sum(y),
        "teacher": len(y) - sum(y),
    }, {"margin": fit(x, y, False), "focal": fit(x, y, True)}


def choose(models, frame, menu, n, w, d):
    if len(menu) != 29 or len(set(menu)) != 29:
        raise ValueError("incomplete menu")
    a, b = frame(menu[n]), frame(menu[w])
    x = features(a, b, n, w, d)
    return {
        "teacher": menu[w],
        "prefix": menu[n],
        **{
            key: menu[n if a["verb"] != b["verb"] and override(m, x) else w]
            for key, m in models.items()
        },
    }


def audit():
    training, models = train()
    frame = evidence(TRIAL)
    final = load(TRIAL / "delivery.json")
    labels = load(TRIAL / "reports-gold.json") + load(TRIAL / "open-gold.json")
    orders = load(TRIAL / "orders.json")
    if len(labels) != 5280 or len(orders) != len(labels):
        raise ValueError("wrong panel")
    with np.load(TRIAL / "differences.npz", allow_pickle=False) as f:
        offsets = f["direct"]
    # Make every decision before examining its target. Keep missing routes.
    picks = []
    for row in orders:
        if row is None:
            picks.append(dict.fromkeys(["teacher", "prefix", *models]))
            continue
        mapping, entries, *_ = row
        menu, w, n, idx = entries[mapping[-1]]
        picks.append(choose(models, frame, menu, n, w, offsets[idx]))
    summary = {}
    outcomes = {}
    for arm in ("teacher", "prefix", *models):
        fields = Counter()
        by_kind = {}
        edits = []
        direct = passive = 0
        scores = []
        for i, (row, selected) in enumerate(zip(labels, picks, strict=True)):
            key = selected[arm]
            g = row["fact"]
            if key != selected["teacher"]:
                edits.append(i)
            if key is not None:
                f = frame(key)
                p, y = delivered(final[str(key)], f)
            else:
                f = p = y = None
            if i < 5120:
                direct += int(f == g)
                passive += int(p == g)
                fields.update(k for k in FIELDS if y and y[k] == g[k])
                scores.append(y == g)
                groups = [
                    "controlled",
                    row["kind"],
                    "denied" if g["negative"] else "positive",
                    "reversed" if g["actor"] > g["recipient"] else "forward",
                ]
            else:
                groups = ["probe_" + row["kind"]]
            for name in groups:
                v = by_kind.setdefault(name, [0, 0, 0])
                v[0] += 1
                v[1] += int(y is not None)
                v[2] += int(y == g)
        outcomes[arm] = scores
        summary[arm] = {
            "direct": direct,
            "passive": passive,
            "returned": sum(scores),
            "fields": dict(fields),
            "groups": by_kind,
            "changed_from_teacher": edits,
            "paired": paired(scores, outcomes["teacher"]),
        }
    return {
        "training": training,
        "routed": sum(r is not None for r in orders),
        "different_verbs": sum(
            frame(r["prefix"])["verb"] != frame(r["teacher"])["verb"]
            for r in picks[:5120]
        ),
        "arms": summary,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    result = audit()
    if args.write:
        save(RESULT, result)
    elif load(RESULT) != result:
        raise ValueError("predicate replay drift")
    print(result["training"], result["different_verbs"])
    for name, r in result["arms"].items():
        print(name, r["returned"], r["paired"], r["groups"]["probe_verbs"])
