"""Historical refits for every chart, plus held-out orientation and mass diagnostics."""

import sys
from pathlib import Path

import numpy as np
from group_bank import training
from q48_data import digest, save
from q48_math import check_lens
from q48_model import load, reference
from q49_model import matrix
from q50_geometry import transforms
from q50_model import margins
from q51_model import EPS, D, features, fit, margin, slots
from q51_train import history
from scipy.special import expit, logsumexp, softmax


def frames(root):
    ref = reference(root)
    z = training(root / "group")[0].reshape(-1, 1024)
    ops = transforms(z, ref.pole, ref.Q)
    v = np.linalg.svd(z - z.mean(0), full_matrices=False)[2][:8].T
    cut = np.median((z - z.mean(0)) @ v, axis=0)
    ops["prefix"] = lambda x: (((x - z.mean(0)) @ v) > cut).astype(float)
    ops["mass"] = ops["native"]
    if (
        digest(root / "background.f32")
        != "0475f968a3ee96991dffa64afa225116db67266dcb2f217a04ab3fcd84bbca5f"
    ):
        raise ValueError("background")
    bg = matrix(root, "background")
    means = {}
    for tag, fn in ops.items():
        a = fn(bg)
        means[tag] = np.stack([a[:336].mean(0), a[336:].mean(0)])
    return ref, ops, means


def build(z, bg, tag):
    k = z[:100].reshape(5, 20, -1)
    x = z[100:200]
    f = features(x, k, bg)
    r = features(z[-10:], k, bg, True)
    if tag == "mass":
        # Keep neutral event selection. Within it use a distinct, fitted RBF log odds.
        a = (x @ k[:, 4:].reshape(80, -1).T).reshape(100, 5, 2, 2, 4)
        logits = logsumexp(32 * a, axis=(2, 4))
        ev = softmax(logsumexp(logits, axis=2), axis=1)
        u = logits[np.arange(len(x)), f["event"]]
        f["base"] = f["m"] = (u[:, 0] - u[:, 1]) / 32
        f["mass"] = ev
        f["joint"] = softmax(logits, axis=2) * ev[:, :, None]
    return f, r


def calibrate(old, new, root):
    _, ops, means = frames(root)
    rows = {key: [[], []] for key in ops}
    for z, pairs, *_ in history(old, new):
        for key, fn in ops.items():
            for stage, g in enumerate(build(fn(z), means[key], key)):
                a = pairs[stage]
                rows[key][stage].append((g["m"][a], g["f"][a]))
    params = {}
    for key, data in rows.items():
        params[key] = [
            fit(*(np.concatenate(x) for x in zip(*stage, strict=True)))
            for stage in data
        ]
    assert params["native"] == load(D / "model.json")["fit"]
    save(root / "frames.json", params)


def redistribute(joint, mass, index, corrected):
    before = joint.copy()
    p = expit(32 * corrected)
    rows = np.arange(len(index))
    before[rows, index] = mass[rows, index, None] * np.column_stack([p, 1 - p])
    if np.any(before < 0) or not np.allclose(before.sum(2), mass, rtol=0, atol=1e-12):
        raise ValueError("mass drift")
    return before


def evaluate(root, study=None, axes_model=None, start=0, stop=None):
    from q51_audit import paired
    from q51_data import N, block

    if study is not None:
        N, block = study
    params = load(D / "frames.json")
    ref, ops, means = frames(root)
    outputs = {tag: [] for tag in ops}
    errors = []
    spec = load(D / "model.json")
    for i in range(start, stop or N):
        raw = matrix(root, i)
        z = np.vstack([raw[:200], raw[242:252]])
        errors.append(float(check_lens(z[100:], z[:100], ref.pole, ref.Q)))
        _, _, _states, ids, y, _, _ = block(i)
        pairs, rpairs = paired(i, block=block)
        X = pairs.ravel()
        refidx = np.array([ids.index(y[j]) for j in X])
        for tag, op in ops.items():
            a = op(z)
            f, r = build(a, means[tag], tag)
            k = a[:100].reshape(5, 20, -1)
            u = k[:, 4:].reshape(5, 2, 8, -1)
            # Same signed Walsh/projective controls at every frame.
            x = a[100:200][X]
            bank = u[f["event"][X]]
            s, prod, relative, _uv, _share, err = margins(
                x.repeat(2, 0), bank.reshape(2 * len(X), 8, -1)
            )
            sign = np.sign(prod)
            axes = k[:, 1] - k[:, 3]
            radii = np.linalg.norm(axes, axis=1)
            cos = axes @ axes.T / np.outer(radii, radii).clip(EPS)
            if tag == "native":
                orig = sign
            # Axis across different dimension frames is measured in the common
            # five-event Gram coordinate system (mean squared off-diagonal).
            endpoint = a[200:].reshape(5, 2, -1)
            dy = endpoint[:, 0] - endpoint[:, 1]
            alignment = np.sum(dy * axes, 1) / (
                np.linalg.norm(dy, axis=1) * radii
            ).clip(EPS)
            record = {
                "length": radii.mean(),
                "axisCoherence": np.mean(cos[~np.eye(5, dtype=bool)] ** 2),
                "returnAlignment2": np.mean(alignment**2),
                "returnPositive": int((alignment > 0).sum()),
                "vanished": int((radii <= EPS).sum()),
                "signedChanges": int((sign != orig).sum()),
                "signedTerms": int(sign.size),
                "powerSwapError": float(abs(s**2 - (-s) ** 2).max()),
                "varianceError": float(err),
                "relativeAbs": abs(relative).mean(0).tolist(),
                "productHits": (
                    (
                        prod.reshape(len(X), 2, 3).mean(1)
                        * np.where(refidx % 2 == 0, 1, -1)[:, None]
                    )
                    > 0
                )
                .sum(0)
                .tolist(),
            }
            for stage, (g, p, truth, chosen) in enumerate(
                [
                    (f, pairs, refidx, spec["proposal"]),
                    (r, rpairs, rpairs.ravel(), spec["receiver"]),
                ]
            ):
                j = p.ravel()
                before = slots(g, g["base"])[j]
                corrected = margin(g, params[tag][stage], chosen)
                comparison = g["m"]
                if axes_model is not None and stage == 0:
                    proposed = axes_model(tag, a[100:200], k, g["event"])
                    corrected, comparison = proposed["factor"], proposed["direct"]
                after = slots(g, corrected)[j]
                good = before == truth
                right = after == truth
                valid = (g["event"][j] == truth // 2) & g["valid"][j]
                a0 = comparison[j].reshape(-1, 2)
                a1 = corrected[j].reshape(-1, 2)
                ok = valid.reshape(-1, 2).all(1)
                record[["proposal", "receiver"][stage]] = {
                    "rows": len(j),
                    "old": int(good.sum()),
                    "new": int(right.sum()),
                    "repairs": int((~good & right).sum()),
                    "damage": int((good & ~right).sum()),
                    "eventMiss": int((~valid).sum()),
                    "abstain": int((after < 0).sum()),
                    "validPairs": int(ok.sum()),
                    "beforeB2": float((a0[ok].mean(1) ** 2).sum()),
                    "afterB2": float((a1[ok].mean(1) ** 2).sum()),
                    "positiveBefore": int((a0[ok, 0] - a0[ok, 1] > 2 * EPS).sum()),
                    "positiveAfter": int((a1[ok, 0] - a1[ok, 1] > 2 * EPS).sum()),
                }
                if axes_model is not None and stage == 0:
                    record["proposal"]["direct"] = int(
                        (slots(g, comparison)[j] == truth).sum()
                    )
                if tag == "mass" and not stage:
                    q = redistribute(g["joint"], g["mass"], g["event"], corrected)
                    record["massError"] = float(abs(q.sum(2) - g["mass"]).max())
            outputs[tag].append(record)
    save(root / "stageRows.json", outputs)
    report = {}
    for key, rows in outputs.items():
        summary = {}
        for field in rows[0]:
            if field in ("proposal", "receiver"):
                summary[field] = {
                    n: sum(d[field][n] for d in rows) for n in rows[0][field]
                }
            else:
                vals = np.asarray([d[field] for d in rows])
                op = (
                    np.max
                    if "Error" in field
                    else np.sum
                    if vals.dtype.kind in "iu"
                    else np.mean
                )
                summary[field] = op(vals, axis=0).tolist()
        report[key] = summary
    save(
        root / "geometry.json",
        {
            "scale": float(ref.Q),
            "gramError": max(errors),
            "frames": report,
            "details": digest(root / "stageRows.json"),
        },
    )


if __name__ == "__main__":
    if len(sys.argv) == 4:
        calibrate(*map(Path, sys.argv[1:]))
    else:
        evaluate(Path(sys.argv[1]))
