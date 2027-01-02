"""Cross-fit downstream and joint deferral on the exposed Q66c trial."""

import argparse
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q66_switch import matrix
from q66_switch_run import PENALTY, normalized, probabilities, softmax
from q66b_vectors import training
from q66c_event import Event, comparison, original, predict, regression
from q66c_keys import sealed
from q66c_measure import ballot, delivered
from q66c_preserve import screen
from q66c_scenarios import TRIAL, train
from q66c_score import switch
from q66c_switch import previous_rows
from q66c_switch_audit import binary, routed, score

RESULT = TRIAL.parent / "defer.json"
FOLDS = 5


def folds(facts):
    """Use the same unordered participant grouping as the original event ridge."""
    return np.array(
        [
            int(digest(" ".join(sorted([r["actor"], r["recipient"]])))[:8], 16) % FOLDS
            for r in facts
        ]
    )


def counts(old, new, y, route, groups):
    rows = []
    for k in range(FOLDS):
        use = groups == k
        ok = use & route
        rows.append(
            {
                "n": int(use.sum()),
                "unrouted": int((use & ~route).sum()),
                "agree_right": int((ok & (old == new) & (old == y)).sum()),
                "agree_wrong": int((ok & (old == new) & (old != y)).sum()),
                "repair": int((ok & (old != y) & (new == y)).sum()),
                "harm": int((ok & (old == y) & (new != y)).sum()),
                "double_miss": int((ok & (old != new) & (old != y) & (new != y)).sum()),
            }
        )
    return rows


def history(reader, work, prior, primary):
    sealed(prior, "train")
    learn, dates = train(), training()
    if (
        sha(work / "learn.f32") != reader.meta["learn"]
        or sha(primary / "panel.json") != reader.meta["primary"]
        or load(work / "learn.json") != [r["text"] for r in learn]
        or load(prior / "train.json") != [r["text"] for r in dates]
    ):
        raise ValueError("changed training stream")
    archived, ref = previous_rows(primary)
    facts = [r["fact"] for r in learn + dates] + ref
    x = unit(
        np.vstack(
            [
                matrix(work / "learn.f32", len(learn)),
                matrix(prior / "train.f32", len(dates)),
                archived,
            ]
        )
    )
    y = np.array([r["count"] - 2 for r in facts])
    groups = folds(facts)
    alternative = np.empty_like(y)
    for k in range(FOLDS):
        keep = groups != k
        beta = regression(x[keep], np.eye(10)[y[keep]])
        alternative[~keep] = predict(x[~keep], beta).argmax(1)
    old = original(x, reader.base).argmax(1)
    out = counts(old, alternative, y, routed(x, reader.base), groups)
    if [
        sum(row[key] for row in out) for key in ("double_miss", "repair", "harm")
    ] != reader.meta["classes"]:
        raise ValueError("wrong historical switch labels")
    return out, x[-len(ref) :], y[-len(ref) :]


def target(y, expert, defer):
    """Mozannar & Sontag (2020), equation (6). Correct experts add a log term."""
    labels = np.eye(10)[y]
    return np.column_stack((labels, expert == y)) if defer else labels


def joint_fit(x, y, expert, defer=True):
    center, scale = x.mean(0), np.maximum(x.std(0), 1e-6)
    z = normalized(x, center, scale)
    t = target(y, expert, defer)
    mass = t.sum(1, keepdims=True)
    w = np.zeros((z.shape[1], t.shape[1]))
    rate = 1 / (np.linalg.norm(z * np.sqrt(mass), 2) ** 2 / (2 * len(x)) + PENALTY)
    for _ in range(240):
        grad = z.T @ (softmax(z @ w) * mass - t) / len(x)
        grad[1:] += PENALTY * w[1:]
        w -= rate * grad
    return center, scale, w


def joint(x, y, expert, query, defer=True):
    center, scale, w = joint_fit(x, y, expert, defer)
    logits = normalized(query, center, scale) @ w
    if not np.isfinite(logits).all():
        raise ValueError("invalid defer logits")
    return logits


def decide(logits, old, new):
    counts = logits[:, :10]
    pick = counts.argmax(1)
    defer = (
        logits[:, 10] >= counts.max(1)
        if logits.shape[1] == 11
        else np.zeros(len(old), bool)
    )
    unsupported = ~defer & (pick != old) & (pick != new)
    action = ~defer & (pick == new) & (old != new)
    return action, defer, unsupported, np.where(defer, old, pick)


def receipts():
    frames = list(map(parse, load(TRIAL / "captions.json")))
    returns = {
        int(k): delivered(v, frames[int(k)])[1]
        for k, v in load(TRIAL / "delivery.json").items()
    }
    with np.load(TRIAL / "differences.npz", allow_pickle=False) as saved:
        offsets = saved["direct"]
    rows = load(TRIAL / "reports-gold.json")
    orders = load(TRIAL / "orders.json")[: len(rows)]
    correct = []
    for order, row in zip(orders, rows, strict=True):
        winners = ballot(order, frames, offsets)
        correct.append(
            [
                returns[winners[arm][1]] == row["fact"]
                for arm in ("original", "unconditional")
            ]
        )
    return [r["fact"] for r in rows], np.array(correct)


def policies(reader, x):
    old = original(x, reader.base)
    prediction = predict(x, reader.beta)
    a, b, z = comparison(old, prediction)
    design = np.column_stack((old, prediction[:, :10], z))
    return a, b, z, design


def crossfit(a, b, z, design, y, correct, groups):
    discord = a != b
    decisions = {
        k: np.zeros(len(y), bool)
        for k in ("count_binary", "return_binary", "reader", "joint")
    }
    extra = {
        k: {"defer": 0, "unsupported": 0, "raw_count": 0} for k in ("reader", "joint")
    }
    labels = {
        "count_binary": (b == y).astype(int) + 2 * (a == y),
        "return_binary": correct[:, 1].astype(int) + 2 * correct[:, 0],
    }
    stats = []
    for k in range(FOLDS):
        hold = groups == k
        if not hold.any():
            raise ValueError("empty participant fold")
        for key, values in labels.items():
            fit = ~hold & discord
            decisions[key][hold] = discord[hold] & binary(z[fit], values[fit], z[hold])
        for key, measures in extra.items():
            logits = joint(
                design[~hold], y[~hold], a[~hold], design[hold], defer=key == "joint"
            )
            change, reject, unknown, raw = decide(logits, a[hold], b[hold])
            decisions[key][hold] = change
            measures["defer"] += int(reject.sum())
            measures["unsupported"] += int(unknown.sum())
            measures["raw_count"] += int((raw == y[hold]).sum())
        stats.append(
            np.bincount(labels["return_binary"][hold & discord], minlength=4).tolist()
        )
    return decisions, extra, stats


def preservation(reader, x, truth):
    a, b, _, _ = policies(reader, x)
    route = routed(x, reader.base)
    if (len(route), route.sum()) != (1632, 1627) or np.any(
        route & ((a != b) | (a != truth))
    ):
        raise ValueError("primary actions no longer coincide")
    # Every constrained action, even a forced fallback, now has the same menu.
    archive = load(TRIAL / "preservation.json")
    result = screen([], False, False)
    if result["checks"] != archive["results"]["primary"]["count_only"]["checks"]:
        raise ValueError("primary preservation drift")
    return {"routed": int(route.sum()), "possible_changes": 0, **result}


def evaluate(work, weights, prior, primary):
    reader = Event(weights)
    history_rows, archive, truth = history(reader, work, prior, primary)
    if load(work / "reports.json") != load(TRIAL / "reports.json"):
        raise ValueError("report order")
    facts, correct = receipts()
    x = unit(matrix(work / "reports.f32", 5120))
    if (
        len(facts) != 5120
        or len({tuple(sorted((r["actor"], r["recipient"]))) for r in facts}) != 64
    ):
        raise ValueError("unexpected trial participant pairs")
    if not routed(x, reader.base).all():
        raise ValueError("missing event route")
    a, b, z, design = policies(reader, x)
    y = np.array([r["count"] - 2 for r in facts])
    groups = folds(facts)
    actions, extra, stats = crossfit(a, b, z, design, y, correct, groups)
    p = probabilities(reader.meta["gate"], z)
    actions.update(
        never=np.zeros(len(y), bool),
        always=a != b,
        q66c=(a != b) & (p[:, 1] > 2 * p[:, 2]),
        no_nuisance=np.array(
            [bool(switch(p)) for p in load(TRIAL / "ablation.json")["rows"]]
        ),
    )
    results = score(actions, a + 2, b + 2)
    for name, change in actions.items():
        results[name]["wrong_count_overrides"] = int((change & (b != y)).sum())
        results[name]["wrong_return_overrides"] = int((change & ~correct[:, 1]).sum())
        results[name]["kept_on_disagreement"] = int((~change & (a != b)).sum())
    return {
        "history": history_rows,
        "trial": counts(a, b, y, np.ones(len(a), bool), groups),
        "trial_return_classes": stats,
        "heads": extra,
        "outcomes": results,
        "primary": preservation(reader, archive, truth),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("work", "weights", "prior", "primary"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = evaluate(args.work, args.weights, args.prior, args.primary)
    if args.write:
        save(RESULT, result)
    elif result != load(RESULT):
        raise ValueError("deferral replay drift")
    print(result["heads"], result["primary"]["decisions"])
