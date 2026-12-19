"""Q18. Fit a shared reference-only correctness model and audit paired decisions."""
import argparse
from math import ceil
from pathlib import Path
import json

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import binomtest, rankdata

from route import (DATA, MODEL, class_scores, checked_vectors, digest, embed, load,
                   normalize, project, reference_bank, validate)

HERE = DATA / "selection"
FEATURES = ("gap", "score", "nearest", "local9", "height", "dilation",
            "walsh1", "walsh2", "walsh3", "sphere123", "sphere456")
MODELS = {"margin": 1, "geometry": 6, "spectral": 11}


def challenge():
    receipt = load(HERE / "receipt.json")
    rows = load(HERE / "queries.json")
    if (receipt["inputs_sha256"] != digest((HERE / "queries.json").read_bytes())
            or receipt["shape"] != [len(rows), 1024] or receipt["pooling"] != "cls"
            or receipt["model"] != MODEL or receipt["encoding"] != "float32-le"):
        raise ValueError("unmatched Q18 inputs")
    chunks = []
    for i, part in enumerate(receipt["parts"]):
        if part["file"] != f"properties-{i:02}.f32":
            raise ValueError("unexpected shard name")
        b = (HERE / part["file"]).read_bytes()
        if digest(b) != part["sha256"]:
            raise ValueError("corrupt shard")
        chunks.append(b)
    raw = b"".join(chunks)
    if digest(raw) != receipt["sha256"]:
        raise ValueError("query order mismatch")
    return rows, checked_vectors(np.frombuffer(raw, dtype="<f4").reshape(-1, 1024), len(rows))


def walsh(inner):
    """Degree averages of all sign products for eight bits, multiplicities 8/28/56."""
    return inner / 8, (inner**2 - 8) / 56, (inner**3 - 22 * inner) / 336


def angular(pc, n):
    # The addition theorem sums all seven signed degree-three real harmonic products.
    radius = np.linalg.norm(pc, axis=1, keepdims=True)
    unit = np.divide(pc, radius, out=np.zeros_like(pc), where=radius > 1e-12)
    m = unit[n:] @ unit[:n].T
    return (5 * m**3 - 3 * m) / 2


def features(bank, labels, x):
    """Return query × chart predictions and query × chart × feature evidence."""
    n = len(bank)
    y = normalize(np.vstack([bank, x]).astype(float))
    ref = np.arange(len(y)) < n
    charts, pcs, power, _ = project(y, ref)
    pole = normalize(y[:n].mean(0, keepdims=True))[0]
    # Project uses six native axes. Fit the eight-bit frame on the same references.
    mu = y[:n].mean(0)
    axes = np.linalg.svd(y[:n] - mu, full_matrices=False)[2][:8]
    families = np.unique(labels)
    membership = (labels[:, None] == families[None, :]).astype(float)
    membership /= membership.sum(0)
    winners, inputs = [], []
    for arm in ("native", "powered"):
        r, q = charts[arm][:n], charts[arm][n:]
        scores = class_scores(r, q, labels, families)
        win, second = np.argsort(-scores, axis=1, kind="stable")[:, :2].T
        top = families[win]
        winners.append(top)
        row = np.arange(len(q))

        def contrast(m):
            return m[row, win] - m[row, second]

        cosine = q @ r.T
        near = np.argsort(-cosine, axis=1, kind="stable")[:, :9]
        s = power if arm == "powered" else 1.
        h = y[n:] @ pole
        dilation = 2 * s / (1 + h + s**2 * (1 - h))
        vals = [contrast(scores), scores[row, win], cosine.max(1),
                (labels[near] == top[:, None]).mean(1), q @ pole, dilation]
        coords = (charts[arm] - mu) @ axes.T
        signs = np.where(coords > np.median(coords[:n], axis=0), 1., -1.)
        kernels = [*walsh(signs[n:] @ signs[:n].T), angular(pcs[arm][:, :3], n),
                   angular(pcs[arm][:, 3:6], n)]
        vals.extend(contrast(k @ membership) for k in kernels)
        inputs.append(np.column_stack(vals))
    return np.stack(winners, axis=1), np.stack(inputs, axis=1)


def predict(model, values):
    width = len(model["slopes"])
    z = (values[..., :width] - model["mean"]) / model["scale"]
    return expit(z @ model["slopes"] + model["intercept"])


def fit(values, correct):
    flat = values.reshape(-1, values.shape[-1])
    mean, scale = flat.mean(0), flat.std(0)
    scale[scale < 1e-12] = 1
    z = (flat - mean) / scale
    target = correct.ravel().astype(float)

    def objective(beta):
        logits = z @ beta[1:] + beta[0]
        residual = expit(logits) - target
        loss = np.sum(np.logaddexp(0, logits) - target * logits) + 5 * (beta[1:] @ beta[1:])
        return loss, np.r_[residual.sum(), z.T @ residual + 10 * beta[1:]]

    opt = minimize(objective, np.zeros(z.shape[1] + 1), jac=True, method="L-BFGS-B",
                   options={"ftol": 1e-12, "maxiter": 300})
    if not opt.success:
        raise ValueError(opt.message)
    model = dict(mean=mean.tolist(), scale=scale.tolist(), slopes=opt.x[1:].tolist(),
                 intercept=float(opt.x[0]))
    model["cutoff"] = float(np.quantile(predict(model, values).max(1), .20))
    return model


def fold_ids(terms):
    return np.array([int(digest(t.encode()), 16) % 5 for t in terms])


def train(bank, labels, terms):
    folds = fold_ids(terms)
    x = np.empty((len(bank), 2, len(FEATURES)))
    predictions = np.empty((len(bank), 2), dtype=labels.dtype)
    for i in range(5):
        train_mask = folds != i
        predictions[~train_mask], x[~train_mask] = features(
            bank[train_mask], labels[train_mask], bank[~train_mask])
    correct = predictions == labels[:, None]
    models = {k: fit(x[..., :width], correct) for k, width in MODELS.items()}
    return dict(models=models, features=list(FEATURES), folds=np.bincount(folds).tolist(),
                reference_sha256=digest(bank.tobytes()), training=paired(correct))


def paired(correct):
    a, b = correct.T
    return dict(n=len(a), native=int(a.sum()), powered=int(b.sum()),
                native_only=int((a & ~b).sum()), powered_only=int((b & ~a).sum()),
                both_wrong=int((~a & ~b).sum()), oracle=int((a | b).sum()))


def decision(winners, values, model):
    scores = predict(model, values)
    switch = (winners[:, 0] != winners[:, 1]) & (scores[:, 1] > scores[:, 0])
    best = scores.max(1)
    return scores, switch, best < model["cutoff"]


def auc(scores, positive):
    n = int(positive.sum())
    if n == 0 or n == len(scores):
        return None
    return float((rankdata(scores)[positive].sum() - n * (n + 1) / 2) / (n * (len(scores) - n)))


def metrics(winners, values, truth, models):
    correct = winners == truth[:, None]
    a, b = correct.T
    different = winners[:, 0] != winners[:, 1]
    k = ceil(len(a) / 5)

    def review(rank):
        chosen = np.argsort(rank, kind="stable")[:k]
        return dict(native_errors=int((~a[chosen]).sum()), error_auc=auc(-rank, ~a))

    report = dict(**paired(correct), disagreements=int(different.sum()), review_budget=k,
                  random_expected_errors=float(k * (~a).mean()), native_gap=review(values[:, 0, 0]))
    for name, model in models.items():
        scores, switch, defer = decision(winners, values, model)
        good = np.where(switch, b, a)
        repairs = int((good & ~a).sum())
        harms = int((a & ~good).sum())
        p = binomtest(repairs, repairs + harms).pvalue if repairs + harms else 1.
        keep = ~defer
        report[name] = dict(
            forced_correct=int(good.sum()), switches=int(switch.sum()),
            repairs=repairs, harms=harms, missed=int((~good & b).sum()),
            p_two_sided=float(p), fixed_budget=review(scores.max(1)),
            improvement_auc_among_disagreements=auc((scores[:, 1]-scores[:, 0])[different],
                                                     (~a & b)[different]),
            accepted=int(keep.sum()), accepted_correct=int((keep & good).sum()),
            native_correct_same_subset=int((keep & a).sum()), accepted_switches=int((keep & switch).sum()),
            errors_left=int((keep & ~good).sum()), native_errors_deferred=int((defer & ~a).sum()))
    return report


def evaluate(rows, x, bank, labels, fitted):
    winners, values = features(bank, labels, x)
    models = fitted["models"]
    scores, switch, defer = decision(winners, values, models["spectral"])
    records = []
    for i, item in enumerate(rows):
        record = {k: v for k, v in item.items() if k != "vector"}
        for j, key in enumerate(("native", "powered")):
            row = values[i, j]
            record[key] = dict(family=winners[i, j], support=float(scores[i, j]),
                               features=dict(zip(FEATURES, row.tolist())))
        choice = "powered" if switch[i] else "native"
        record.update(forced=choice, action="evidence" if defer[i] else choice,
                      candidate=None if defer[i] else record[choice]["family"])
        records.append(record)
    result = dict(model=MODEL, vector_sha256=digest(x.tobytes()), records=records,
                  cutoff=models["spectral"]["cutoff"], audit_only=True)
    labelled = np.array(["label" in r for r in rows])
    if labelled.any():
        truth = np.array([r["label"] for r in rows if "label" in r])
        result["metrics"] = metrics(winners[labelled], values[labelled], truth, models)
    return result


def datasets():
    rows, bank = reference_bank()
    mask = np.array([r["split"] == "reference" for r in rows])
    terms = [r["term"] for r in rows if r["split"] == "reference"]
    labels = np.array([r["family"] for r in rows])[mask]
    field = [dict(id=r["term"], text=r["text"], label=r["family"]) for r in rows if r["split"] == "field"]
    return bank[mask], labels, terms, (field, bank[~mask])


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True, help="new output directory")
    p.add_argument("--input", type=Path, help="Q17 JSON batch instead of both research replays")
    args = p.parse_args()
    if args.out.exists():
        p.error("choose a new output directory")
    bank, labels, terms, field = datasets()
    fitted = train(bank, labels, terms)
    if args.input:
        items = load(args.input)
        validate(items, set(labels))
        x = (checked_vectors([item["vector"] for item in items], len(items))
             if "vector" in items[0] else embed([item["text"] for item in items]))
        batches = {"batch": (items, x)}
    else:
        batches = {"field": field, "properties": challenge()}
    args.out.mkdir(parents=True)
    write(args.out / "model.json", fitted)
    summaries, reports = {}, {}
    for key, (items, x) in batches.items():
        result = evaluate(items, x, bank, labels, fitted)
        write(args.out / f"{key}.json", result)
        reports[key] = result
        summaries[key] = result.get("metrics", {"unlabelled": len(items)})
    write(args.out / "results.json", summaries)
    # Render audit-only alternatives separately from Q17's source decisions.
    payload = json.dumps(dict(model=fitted, groups=dict(reversed(list(reports.items())))), allow_nan=False)
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    page = template.replace("__DATA__", payload.replace("<", "\\u003c"))
    (args.out / "review.html").write_text(page, encoding="utf8")
    print(json.dumps(summaries, indent=2))
