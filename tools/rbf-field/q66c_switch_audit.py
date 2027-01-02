"""Retrospective Q66c count switches. No proposal or candidate is reranked."""

import argparse
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q66_switch import matrix
from q66_switch_run import PENALTY, head, normalized, probabilities, softmax
from q66b_vectors import training
from q66c_event import Event, comparison, original, predict, regression
from q66c_keys import sealed
from q66c_measure import ballot, delivered
from q66c_scenarios import TRIAL, train
from q66c_score import switch
from q66c_switch import COST, previous_rows

RESULT = TRIAL.parent / "switch-audit.json"


def binary_fit(features, labels):
    """Drop double misses, then fit a binary head with twice the damage cost."""
    use = labels != 0
    if set(labels[use]) != {1, 2}:
        raise ValueError("need both repair and damage examples")
    x = features[use]
    center, scale = x.mean(0), np.maximum(x.std(0), 1e-6)
    z = normalized(x, center, scale)
    # Column 0 keeps the old count. Column 1 switches to the event count.
    target = np.eye(2)[(labels[use] == 1).astype(int)]
    cost = np.where(labels[use] == 2, COST, 1.0)
    cost /= cost.sum()
    rate = 1 / (np.linalg.norm(z * np.sqrt(cost[:, None]), 2) ** 2 / 2 + PENALTY)
    w = np.zeros((z.shape[1], 2))
    for _ in range(240):
        gradient = z.T @ ((softmax(z @ w) - target) * cost[:, None])
        gradient[1:] += PENALTY * w[1:]
        w -= rate * gradient
    return center, scale, w


def binary(features, labels, query):
    center, scale, w = binary_fit(features, labels)
    logits = normalized(query, center, scale) @ w
    if not np.isfinite(logits).all():
        raise ValueError("invalid binary scores")
    return logits[:, 1] > logits[:, 0]


def classes(y):
    return np.bincount(y, minlength=3).tolist()


def routed(x, base):
    w = base.router
    return ((x - w["mean"]) @ w["weights"] + w["offset"]).argmax(1) == 0


def ridge_pair(x, targets):
    full = regression(x, targets)
    event_only = regression(x, targets[:, :10])
    err = float(np.max(np.abs(full[:, :10] - event_only)))
    if not np.isfinite(err) or err > 1e-10:
        raise ValueError("event coefficients changed")
    return full, err


def fit(reader, work, prior, primary):
    learn, dates = train(), training()
    sealed(prior, "train")
    if (
        sha(work / "learn.f32") != reader.meta["learn"]
        or sha(primary / "panel.json") != reader.meta["primary"]
        or sha(prior / "train.f32") != reader.meta["dated"]
        or [r["text"] for r in learn] != load(work / "learn.json")
        or [r["text"] for r in dates] != load(prior / "train.json")
    ):
        raise ValueError("training order")
    archived, ref = previous_rows(primary)
    x = unit(
        np.vstack(
            [
                matrix(work / "learn.f32", len(learn)),
                matrix(prior / "train.f32", len(dates)),
                archived,
            ]
        )
    )
    facts = [r["fact"] for r in learn + dates] + ref
    counts = np.array([r["count"] - 2 for r in facts])
    nuisance = np.array(
        [r["distractor"] for r in learn] + [r["day"] for r in dates] + [0] * len(ref)
    )
    y = np.column_stack([np.eye(10)[counts], nuisance[:, None] == np.arange(2, 12)])
    folds = np.array(
        [
            int(digest(" ".join(sorted((r["actor"], r["recipient"]))))[:8], 16) % 5
            for r in facts
        ]
    )
    full, error = ridge_pair(x, y)
    if not np.allclose(full, reader.beta, rtol=0, atol=1e-10):
        raise ValueError("refit differs from released model")
    oof = np.empty_like(y)
    for k in range(5):
        hold = folds == k
        beta, diff = ridge_pair(x[~hold], y[~hold])
        error = max(error, diff)
        oof[hold] = predict(x[hold], beta)
    a, b, z = comparison(original(x, reader.base), oof)
    keep = routed(x, reader.base) & (a != b)
    labels = (b == counts).astype(int) + 2 * (a == counts).astype(int)
    eligible = labels[keep]
    full_gate = head(z[keep], eligible)
    reduced = head(z[keep, :10], eligible)
    for result, frozen in [
        (full_gate, reader.meta["gate"]),
        (reduced, load(TRIAL / "ablation.json")["model"]),
    ]:
        for key in frozen:
            if not np.allclose(result[key], frozen[key], rtol=0, atol=1e-9):
                raise ValueError("switch refit drift")
    if classes(eligible) != reader.meta["classes"]:
        raise ValueError("class counts changed")
    stats = {
        "observations": len(x),
        "routed": int(routed(x, reader.base).sum()),
        "classes": classes(eligible),
        "max_ridge_difference": error,
        "fold_classes": [classes(labels[keep & (folds == k)]) for k in range(5)],
    }
    return z[keep], eligible, reduced, stats, x[-len(ref) :]


def policies(reader, x, features, labels, reduced):
    a, b, z = comparison(original(x, reader.base), predict(x, reader.beta))
    disagree = routed(x, reader.base) & (a != b)

    def choose(gate, q):
        p = probabilities(gate, q)
        return disagree & (p[:, 1] > COST * p[:, 2])

    actions = {
        "never": np.zeros_like(disagree),
        "always": disagree,
        "q66c": choose(reader.meta["gate"], z),
        "no_nuisance": choose(reduced, z[:, :10]),
        "binary": disagree & binary(features, labels, z),
        "binary_no_nuisance": disagree & binary(features[:, :10], labels, z[:, :10]),
    }
    return actions, a + 2, b + 2


def flips(policy, baseline):
    delta = policy.astype(int) - baseline.astype(int)
    blocks = delta.reshape(64, 80).sum(1)
    return {
        "repaired": int((delta > 0).sum()),
        "harmed": int((delta < 0).sum()),
        "net": int(delta.sum()),
        "positive_pairs": int((blocks > 0).sum()),
        "negative_pairs": int((blocks < 0).sum()),
    }


def score(actions, old, new):
    gold = load(TRIAL / "reports-gold.json")
    orders = load(TRIAL / "orders.json")[: len(gold)]
    frames = list(map(parse, load(TRIAL / "captions.json")))
    returns = {
        int(i): delivered(d, frames[int(i)])
        for i, d in load(TRIAL / "delivery.json").items()
    }
    with np.load(TRIAL / "differences.npz", allow_pickle=False) as saved:
        offsets = saved["direct"]
    metrics = ("count", "offered", "selected", "passive", "returned")
    scores = np.zeros((len(gold), 2, len(metrics)), bool)
    reduced = load(TRIAL / "ablation.json")["rows"]
    for i, (r, order, p) in enumerate(zip(gold, orders, reduced, strict=True)):
        if r["block"] != i // 80 or not order:
            raise ValueError("controlled route or block changed")
        winners = ballot(order, frames, offsets)
        if (
            actions["q66c"][i] != (order[0][5] != 0)
            or actions["no_nuisance"][i] != bool(switch(p))
            or actions["always"][i] != (order[0][4] != 0)
        ):
            raise ValueError("frozen switch changed")
        truth = r["fact"]
        for arm, name in enumerate(("original", "unconditional")):
            ids, idx, _ = winners[name]
            f = frames[idx]
            if f["count"] != (new if arm else old)[i]:
                raise ValueError("different count menu")
            passive, final = returns[idx]
            scores[i, arm] = (
                f["count"] == truth["count"],
                any(frames[j] == truth for j in ids),
                f == truth,
                passive == truth,
                final == truth,
            )
    selected = {
        k: scores[np.arange(len(gold)), a.astype(int)] for k, a in actions.items()
    }
    out = {}
    for k, v in selected.items():
        out[k] = dict(zip(metrics, v.sum(0).tolist(), strict=True))
        out[k].update(
            changes=int(actions[k].sum()),
            count_vs_never=flips(v[:, 0], selected["never"][:, 0]),
            return_vs_never=flips(v[:, -1], selected["never"][:, -1]),
            return_vs_q66c=flips(v[:, -1], selected["q66c"][:, -1]),
            changed_vs_q66c=int((actions[k] != actions["q66c"]).sum()),
        )
    return out


def audit(work, weights, prior, primary):
    reader = Event(weights)
    features, labels, reduced, meta, archive = fit(reader, work, prior, primary)
    if load(work / "reports.json") != load(TRIAL / "reports.json"):
        raise ValueError("report order")
    x = unit(matrix(work / "reports.f32", 5120))
    out = score(*policies(reader, x, features, labels, reduced))
    earlier = policies(reader, archive, features, labels, reduced)[0]
    return {
        "fit": meta,
        "outcomes": out,
        "archive_routed": int(routed(archive, reader.base).sum()),
        "archive_changes": {k: int(v.sum()) for k, v in earlier.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("work", "weights", "prior", "primary"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    report = audit(args.work, args.weights, args.prior, args.primary)
    if args.write:
        save(RESULT, report)
    else:
        expected = load(RESULT)
        # The machine-precision residual depends on the BLAS kernel. ridge_pair
        # bounds it for every fold independently of the archived reference.
        expected["fit"]["max_ridge_difference"] = report["fit"]["max_ridge_difference"]
        if report != expected:
            raise ValueError("switch audit drift")
    print(report)
