"""Retrospective Q18 menu audit. Offline checks run on every invocation."""

import argparse
import json
from pathlib import Path

import numpy as np
import selection as old
from scipy.optimize import minimize
from scipy.special import log_softmax
from scipy.stats import binomtest

HERE = old.DATA / "recovery-audit/q18"
CHARTS = ("native", "powered")
FEATURES = [
    f"{feature}_{arm}" for feature in ("rbf", "max", "share9") for arm in CHARTS
]


def votes(cosine, labels):
    indices = np.argsort(-cosine, axis=1, kind="stable")[:, :9]
    neighbors = labels[indices]
    counts = (neighbors[:, :, None] == neighbors[:, None, :]).sum(axis=2)
    plurality = neighbors[np.arange(len(cosine)), counts.argmax(axis=1)]
    return neighbors, plurality


def evidence(bank, labels, families, x):
    """Return one feature tensor and the candidate families without evaluation metadata."""
    n = len(bank)
    rows = old.normalize(np.vstack([bank, x]).astype(float))
    charts, *_ = old.project(rows, np.arange(len(rows)) < n)
    rbf, maxima, share, menus, differences = [], [], [], [], {}
    for name in CHARTS:
        r, q = charts[name][:n], charts[name][n:]
        score = old.class_scores(r, q, labels, families)
        similarity = q @ r.T
        near, mode = votes(similarity, labels)
        if name == "native":
            additions = [near[:, 0], mode]
        menus.append(families[score.argmax(axis=1)])
        rbf.append(score)
        maxima.append(
            np.column_stack([similarity[:, labels == c].max(1) for c in families])
        )
        share.append((near[:, :, None] == families).mean(axis=1))
        differences[name] = similarity - similarity.max(axis=1, keepdims=True)
        # Verify all values against an independent coordinate sum.
        direct = np.einsum("id,jd->ij", q, r)
        np.testing.assert_allclose(
            differences[name], direct - direct.max(1, keepdims=True), atol=1e-12, rtol=0
        )
    return (
        np.stack(rbf + maxima + share, axis=2),
        np.column_stack(menus + additions),
        differences,
    )


def train(bank, labels, terms, differences):
    families = np.unique(labels)
    folds = old.fold_ids(terms)
    features = np.empty((len(labels), len(families), len(FEATURES)))
    used = np.zeros(len(labels), dtype=int)
    for fold in range(5):
        train_ids = np.flatnonzero(folds != fold)
        test_ids = np.flatnonzero(folds == fold)
        assert len(test_ids) and not np.intersect1d(train_ids, test_ids).size
        assert np.array_equal(np.unique(labels[train_ids]), families)
        features[test_ids], _, gaps = evidence(
            bank[train_ids], labels[train_ids], families, bank[test_ids]
        )
        for name in CHARTS:
            differences[f"fold{fold}_{name}"] = gaps[name]
        used[test_ids] += 1
    assert np.all(used == 1)
    mean, scale = features.mean((0, 1)), features.std((0, 1))
    scale[scale < 1e-12] = 1
    z = (features - mean) / scale
    target = (labels[:, None] == families).astype(float)

    def objective(w):
        scores = log_softmax(z @ w, axis=1)
        value = -(target * scores).sum() + 5 * (w @ w)
        grad = np.einsum("ij,ijk->k", np.exp(scores) - target, z) + 10 * w
        return value, grad

    result = minimize(
        objective,
        np.zeros(z.shape[-1]),
        jac=True,
        method="L-BFGS-B",
        options={"ftol": 1e-13, "maxiter": 300},
    )
    if not result.success or np.max(np.abs(result.jac)) > 1e-4:
        raise ValueError(result.message)
    return {
        "reference_sha256": old.digest(bank.tobytes()),
        "families": families.tolist(),
        "terms": terms,
        "folds": folds.tolist(),
        "features": FEATURES,
        "mean": mean.tolist(),
        "scale": scale.tolist(),
        "weights": result.x.tolist(),
    }


def choose(scores, families, menu):
    # Preserve the ordered menu for ties, including repetitions of a family.
    index = np.searchsorted(families, menu)
    return menu[
        np.arange(len(menu)), np.take_along_axis(scores, index, axis=1).argmax(axis=1)
    ]


def predict(bank, labels, fit, vectors):
    fam = np.asarray(fit["families"])
    feature, menu, gaps = evidence(bank, labels, fam, vectors)
    scores = ((feature - fit["mean"]) / fit["scale"]) @ fit["weights"]
    choices = dict(
        zip(("native", "powered", "nearest", "plurality"), menu.T, strict=True)
    )
    choices.update(
        restricted=choose(scores, fam, menu[:, :2]),
        expanded=choose(scores, fam, menu),
        unrestricted=fam[scores.argmax(1)],
    )
    return choices, menu, scores, gaps


def compare(base, predicted, truth):
    before = base == truth
    after = predicted == truth
    repairs, harms = int((~before & after).sum()), int((before & ~after).sum())
    wrong_swap = int((~before & ~after & (predicted != base)).sum())
    assert int(after.sum()) == int(before.sum()) + repairs - harms
    assert int((predicted != base).sum()) == repairs + harms + wrong_swap
    p = float(binomtest(repairs, repairs + harms).pvalue) if repairs + harms else 1.0
    return {
        "correct": int(after.sum()),
        "repairs": repairs,
        "harms": harms,
        "net": repairs - harms,
        "wrong_swap": wrong_swap,
        "p_two_sided": p,
    }


def panel(key, rows, vectors, bank, labels, fit, differences):
    frozen = old.load(old.HERE / "model.json")
    saved = old.load(old.HERE / "results.json")[key]
    assert frozen["reference_sha256"] == old.digest(bank.tobytes())
    original, values = old.features(bank, labels, vectors)
    _, switch, _ = old.decision(original, values, frozen["models"]["spectral"])
    spectral = original[np.arange(len(rows)), switch.astype(int)]
    truth = np.asarray([r["label"] for r in rows])
    paired = old.paired(original == truth[:, None])
    assert paired == {k: saved[k] for k in paired}
    baseline = compare(original[:, 0], spectral, truth)
    assert baseline["correct"] == saved["spectral"]["forced_correct"]
    for name in ("repairs", "harms"):
        assert baseline[name] == saved["spectral"][name]
    pred, menu, scores, gaps = predict(bank, labels, fit, vectors)
    np.testing.assert_array_equal(original, menu[:, :2])
    for i in (0, len(rows) // 2, len(rows) - 1):
        alone, _, one, _ = predict(bank, labels, fit, vectors[i : i + 1])
        assert all(alone[arm][0] == pred[arm][i] for arm in alone)
        np.testing.assert_allclose(one[0], scores[i], atol=1e-10, rtol=0)
    for name in CHARTS:
        differences[f"{key}_{name}"] = gaps[name]
    pred["spectral"] = spectral
    pair = (menu[:, :2] == truth[:, None]).any(1)
    offered = (menu == truth[:, None]).any(1)
    gain = offered & ~pair
    assert np.all(~pair | offered)
    for arm, columns in (("restricted", 2), ("expanded", 4)):
        assert (pred[arm][:, None] == menu[:, :columns]).any(1).all()
    outcomes = {
        arm: compare(pred["native"], answer, truth) for arm, answer in pred.items()
    }
    counts = {
        "n": len(rows),
        "query_sha256": old.digest(vectors.tobytes()),
        "pair_ceiling": int(pair.sum()),
        "expanded_ceiling": int(offered.sum()),
        "new_targets": int(gain.sum()),
        "new_selected": int((gain & (pred["expanded"] == truth)).sum()),
        "outcomes": outcomes,
    }
    assert outcomes["expanded"]["correct"] <= counts["expanded_ceiling"]
    assert outcomes["restricted"]["correct"] <= counts["pair_ceiling"]
    decisions = {
        "ids": [r["id"] for r in rows],
        "choices": {k: v.tolist() for k, v in pred.items()},
        "logits": scores.tolist(),
    }
    return counts, decisions


def run():
    # Stable nearest and tied plurality, and a first-slot tie in the family score.
    near, mode = votes(np.ones((1, 9)), np.array(list("BAACBCDEF")))
    assert near[0, 0] == mode[0] == "B"
    assert (
        choose(np.zeros((1, 2)), np.array(["A", "B"]), np.array([["B", "A"]]))[0] == "B"
    )
    bank, labels, terms, field = old.datasets()
    differences = {}
    fit = train(bank, labels, terms, differences)
    summary, choices = {}, {}
    for key, (rows, x) in (("field", field), ("properties", old.challenge())):
        summary[key], choices[key] = panel(key, rows, x, bank, labels, fit, differences)
    return fit, summary, choices, differences


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        help="write a new directory instead of verifying saved results",
    )
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("replay needs assertions")
    fit, summary, choices, differences = run()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
        for name, value in (
            ("model", fit),
            ("summary", summary),
            ("decisions", choices),
        ):
            (args.output / f"{name}.json").write_text(
                json.dumps(value, allow_nan=False, separators=(",", ":")) + "\n"
            )
        for key in ("fold", "field", "properties"):
            np.savez_compressed(
                args.output / f"{key}-cosine.npz",
                **{k: v for k, v in differences.items() if k.startswith(key)},
            )
    else:
        assert old.load(HERE / "summary.json") == summary
        model = old.load(HERE / "model.json")
        for key in ("mean", "scale", "weights"):
            np.testing.assert_allclose(model.pop(key), fit.pop(key), atol=1e-7, rtol=0)
        assert model == fit
        decisions = old.load(HERE / "decisions.json")
        for key, actual in choices.items():
            np.testing.assert_allclose(
                decisions[key].pop("logits"), actual.pop("logits"), atol=1e-6, rtol=0
            )
        assert decisions == choices
        for prefix in ("fold", "field", "properties"):
            with np.load(HERE / f"{prefix}-cosine.npz", allow_pickle=False) as data:
                assert set(data.files) == {
                    k for k in differences if k.startswith(prefix)
                }
                for k in data.files:
                    np.testing.assert_allclose(
                        data[k], differences[k], atol=1e-12, rtol=0
                    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
