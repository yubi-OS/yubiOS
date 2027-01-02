"""Training-only rank controls for Q66c with public, two-menu delivery replay."""

import argparse
from pathlib import Path

import numpy as np
from q53_data import load, save
from q54_decoder import unit
from q55_freeze import digest
from q66_switch import matrix
from q66b_vectors import training
from q66c_event import RIDGE, Event, predict, regression
from q66c_scenarios import TRIAL, train
from q66c_switch import previous_rows
from q66c_switch_audit import RESULT, fit, policies, routed, score

OUTPUT = TRIAL.parent / "rank.json"
RANK = 8
ARMS = ("event8", "joint8")


def project(x, y, beta, rank):
    """Reduced-rank ridge via the right singular space of the augmented fitted values."""
    if (
        x.ndim != 2
        or y.ndim != 2
        or len(x) != len(y)
        or len(x) == 0
        or beta.shape != (x.shape[1] + 1, y.shape[1])
        or not 1 <= rank <= y.shape[1]
    ):
        raise ValueError("inconsistent regression shape or rank")
    mean = x.mean(0)
    b = beta[:-1]
    fitted = (x - mean) @ b
    gram = fitted.T @ fitted + RIDGE * (b.T @ b)
    if not np.isfinite(gram).all():
        raise ValueError("invalid ridge fit")
    values, v = np.linalg.eigh(gram)
    if rank < len(values) and values[-rank] - values[-rank - 1] <= 1e-12 * max(
        1, values[-1]
    ):
        raise ValueError("nonunique truncated subspace")
    v = v[:, -rank:]
    p = v @ v.T
    slopes = b @ p
    return np.vstack((slopes, y.mean(0) - mean @ slopes)), p


def models(x, y):
    joint = regression(x, y)
    event = regression(x, y[:, :10])
    if not np.allclose(event, joint[:, :10], atol=1e-10, rtol=0):
        raise ValueError("unrestricted event fit drift")
    single, _ = project(x, y[:, :10], event, RANK)
    multi, p = project(x, y, joint, RANK)
    norm = float(np.linalg.norm(p[:10, 10:]))
    if norm < 1e-8:
        raise ValueError("no event-nuisance coupling")
    return {"full": event, "event8": single, "joint8": multi[:, :10]}, round(norm, 7)


def training_rows(work, prior, archive, primary):
    """Caller fit() verifies the same files and their row order first."""
    learn, dates = train(), training()
    _, ref = previous_rows(primary)
    facts = [r["fact"] for r in learn + dates] + ref
    x = np.vstack(
        [
            unit(matrix(work / "learn.f32", len(learn))),
            unit(matrix(prior / "train.f32", len(dates))),
            archive,
        ]
    )
    counts = np.array([f["count"] - 2 for f in facts])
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
    return x, y, folds


def count_stats(pred, truth):
    baseline = pred["full"]
    return {
        arm: {
            "errors": int(sum(v != truth)),
            "repairs_vs_full": int(sum((v == truth) & (baseline != truth))),
            "harms_vs_full": int(sum((v != truth) & (baseline == truth))),
            "different_vs_full": int(sum(v != baseline)),
        }
        for arm, v in pred.items()
    }


def validate(x, y, folds):
    held = {name: np.full(len(x), -1) for name in ("full", *ARMS)}
    folds_used = []
    for k in range(5):
        hold = folds == k
        if not hold.any():
            raise ValueError("empty dyad fold")
        fitted, coupling = models(x[~hold], y[~hold])
        for name, beta in fitted.items():
            held[name][hold] = predict(x[hold], beta).argmax(1)
        folds_used.append({"rows": int(hold.sum()), "cross_norm": coupling})
    if (held["full"] < 0).any():
        raise ValueError("missing held-out rows")
    return {"folds": folds_used, "raw": count_stats(held, y[:, :10].argmax(1))}


def veto(change, proposed, aux):
    """Keep the native count unless the auxiliary reader endorses the proposed change."""
    if (
        change.dtype != bool
        or change.ndim != 1
        or change.shape != proposed.shape
        or aux.shape != change.shape
    ):
        raise ValueError("misaligned actions")
    return change & (proposed == aux)


def public_replay(receipt):
    """Inputs are frozen raw count predictions. No evaluation labels enter routing."""
    n = 5120
    raw = {k: np.asarray(receipt[k]) for k in ("native", "full", *ARMS)}
    for v in raw.values():
        if v.shape != (n,) or v.dtype.kind not in "iu" or min(v) < 2 or max(v) > 11:
            raise ValueError("invalid count prediction")
    old = raw.pop("native")
    new = raw["full"]
    actions = {"never": np.zeros(n, bool), "always": new != old}
    for name in ("q66c", "no_nuisance"):
        idx = np.asarray(receipt[name])
        if (
            idx.dtype.kind not in "iu"
            or idx.tolist() != sorted(set(idx.tolist()))
            or min(idx) < 0
            or max(idx) >= n
        ):
            raise ValueError("invalid change set")
        actions[name] = np.isin(np.arange(n), idx)
    for name in ARMS:
        actions[name] = veto(actions["no_nuisance"], new, raw[name])
    # score() checks every original action, count, menu and choice against the public trial.
    scores = score(actions, old, new)
    baseline = load(RESULT)["outcomes"]
    if any(scores[k] != baseline[k] for k in baseline if k in scores):
        raise ValueError("frozen outcome drift")
    truth = np.array([r["fact"]["count"] for r in load(TRIAL / "reports-gold.json")])
    for values in scores.values():
        flips = values["return_vs_never"]
        values["repairs_minus_twice_harms"] = flips["repaired"] - 2 * flips["harmed"]
    return {"held_counts": count_stats(raw, truth), "delivery": scores}


def audit(work, weights, prior, primary):
    reader = Event(weights)
    features, labels, reduced, _, archive = fit(reader, work, prior, primary)
    x, y, folds = training_rows(work, prior, archive, primary)
    oof = validate(x, y, folds)
    fitted, coupling = models(x, y)
    if not np.allclose(fitted["full"], reader.beta[:, :10], atol=1e-10, rtol=0):
        raise ValueError("training drift")
    if load(work / "reports.json") != load(TRIAL / "reports.json"):
        raise ValueError("report order")
    query = unit(matrix(work / "reports.f32", 5120))
    actions, old, new = policies(reader, query, features, labels, reduced)
    predictions = {k: predict(query, b).argmax(1) + 2 for k, b in fitted.items()}
    if not np.array_equal(predictions["full"], new):
        raise ValueError("dropping nuisance changed full proposal")
    receipt = {k: v.tolist() for k, v in predictions.items()}
    receipt["native"] = old.tolist()
    for k in ("q66c", "no_nuisance"):
        receipt[k] = np.flatnonzero(actions[k]).tolist()

    a, _, proposed = policies(reader, archive, features, labels, reduced)
    routes = routed(archive, reader.base)
    changes = {}
    for name in ARMS:
        aux = predict(archive, fitted[name]).argmax(1) + 2
        changes[name] = int(veto(a["no_nuisance"], proposed, aux).sum())
    return {
        "rank": RANK,
        "cross_norm": coupling,
        "oof": oof,
        "receipt": receipt,
        "archive": {
            "rows": len(archive),
            "routed": int(routes.sum()),
            "changes": changes,
        },
        **public_replay(receipt),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", nargs="*", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if not args.directories and not args.write:
        frozen = load(OUTPUT)
        for key, value in public_replay(frozen["receipt"]).items():
            if value != frozen[key]:
                raise ValueError("public recount drift")
    elif len(args.directories) == 4:
        frozen = audit(*args.directories)
        if args.write:
            save(OUTPUT, frozen)
        elif load(OUTPUT) != frozen:
            raise ValueError("numerical recount drift")
    else:
        parser.error("provide work weights prior primary for numerical replay")
    print(frozen["held_counts"], frozen["archive"])
