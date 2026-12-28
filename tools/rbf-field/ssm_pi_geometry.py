"""Read-only geometry controls on the locked G1–G4 transfer capture.

Every vector read uses only that query and 16 registry keys. Pairing and the
source sender enter afterwards to score both potential receipts and the one sent.
"""

import numpy as np
from q53_data import load, sha
from ssm_cross_evidence import learned
from ssm_cross_fit import groups, load_bank, observations
from ssm_cross_panel import ROOT
from ssm_cross_route import Y, observe, unit
from ssm_information import scores
from ssm_phase_geometry import soft


def _class_scores(cosine):
    """Stable individual order and equal-weight sender contrasts per score family."""
    if cosine.ndim != 2 or cosine.shape[1] != 16 or not np.isfinite(cosine).all():
        raise ValueError("expected 16 finite key similarities")
    rules = scores(cosine)
    order = {k: np.argsort(-v, axis=1, kind="stable") for k, v in rules.items()}
    pooled = {k: v @ Y / 8 for k, v in rules.items()}
    # The difference of mean log densities and the log of a density mixture
    # are distinct. Normalization over all keys preserves the mixture decision.
    pooled["density_mixture"] = soft(rules["gaussian_1024"]) @ Y
    pooled["gibbs64"] = soft(64 * cosine) @ Y
    pooled["nearest"] = Y[order["cosine"][:, 0]]
    for name in ("gaussian_1", "gaussian_1024"):
        if not np.allclose(pooled[name], 1024 * pooled["cosine"], atol=1e-10):
            raise ValueError("fixed-scale log contrast")
    return order, pooled, abs(rules["gelu"] - rules["gelu_approx"]).max(axis=1)


def _matched(q, keys):
    """Reference-only midpoint correction and equal-prior Gaussian log odds."""
    if keys.ndim != 2 or len(keys) != 16 or q.ndim != 2 or q.shape[1] != keys.shape[1]:
        raise ValueError("expected aligned query and 16 reference vectors")
    out = {}
    for arm, mask in [
        ("all", np.ones(16, dtype=bool)),
        ("passive", np.arange(16) % 4 >= 2),
    ]:
        r = keys[mask]
        y = Y[mask]
        mu = r.mean(axis=0)
        d = r[y > 0].mean(axis=0) - r[y < 0].mean(axis=0)
        out[arm + "_raw"] = q @ d
        out[arm + "_centered"] = (q - mu) @ d
        # Sigma = I/width + U.T U. Within-sender scatter, ML denominator.
        # Solve for Sigma^-1 d in reference space by the Woodbury identity.
        width = r.shape[1]
        u = (r - mu - y[:, None] * d / 2) / np.sqrt(len(r))
        beta = width * (
            d - u.T @ np.linalg.solve(np.eye(len(r)) / width + u @ u.T, u @ d)
        )
        out[arm + "_gaussian"] = (q - mu) @ beta
    return out


def _paired(pair):
    """Sender-zero margins in two opposing potential receipts per input."""
    decoded = pair < 0
    separation = (pair[:, 0] - pair[:, 1]) / 2
    bias = pair.mean(axis=1)
    return {
        "both_correct": int((~decoded[:, 0] & decoded[:, 1]).sum()),
        "same_sender": int((decoded[:, 0] == decoded[:, 1]).sum()),
        "both_reversed": int((decoded[:, 0] & ~decoded[:, 1]).sum()),
        "positive_separation": int((separation > 0).sum()),
        "bias_dominated": int((abs(bias) > abs(separation)).sum()),
        "tie_rows": int((pair == 0).any(axis=1).sum()),
        "minimum_half_gap": float(separation.min()),
    }


def _geometry(pair):
    left, right = pair[:, 0], pair[:, 1]
    d = np.linalg.norm(left - right, axis=1)
    c = np.einsum("ij,ij->i", left, right)
    angle = np.arccos(np.clip(c, -1, 1)) / np.pi
    return {
        "equal_unit_vectors": int((d == 0).sum()),
        "min_chord": float(d.min()),
        "median_chord": float(np.median(d)),
        "median_cosine": float(np.median(c)),
        "median_angular_distance": float(np.median(angle)),
        "median_angular_similarity": float(np.median(1 - angle)),
    }


def _panel(rows, bank, model):
    cs, back, selected, truth, aux = [], [], [], [], []
    receipt_texts = []
    for block in groups(rows):
        k, _, _, queries, keys = observations(bank, block, True)
        n = len(queries) // 3
        z = unit(np.stack([bank[t] for t in queries]).astype(float))
        ref = unit(np.stack([bank[t] for t in keys]).astype(float))
        b = _matched(z, ref)
        b["field"] = observe(k[:, -1], model["field"]).real
        b["native_fit"] = observe(k[:, 0], model["native"]).real
        if not np.allclose(k[:, 0], z @ ref.T, atol=1e-12):
            raise ValueError("native read")
        ix = np.column_stack((np.arange(n), np.arange(n, 3 * n).reshape(n, 2)))
        cs.append(k[ix, 0, :])
        aux.append({key: v[ix] for key, v in b.items()})
        back.append(z[ix[:, 1:]])
        receipt_texts.extend(zip(queries[n::2], queries[n + 1 :: 2], strict=True))
        for r in block:
            selected.extend(learned(r, model["source"]).actor)
            truth.extend(f[0] for f in r["facts"])
    selected, truth = np.array(selected), np.array(truth)
    n = len(truth)
    cos = np.vstack(cs)
    rank, pooled, err = _class_scores(cos.reshape(-1, 16))
    top = {key: v.reshape(n, 3, 16) for key, v in rank.items()}
    arm = {key: v.reshape(n, 3) for key, v in pooled.items()}
    for name in aux[0]:
        arm[name] = np.vstack([b[name] for b in aux])
    if not np.allclose(arm["all_raw"], arm["cosine"], atol=1e-12):
        raise ValueError("unmatched role contrast")
    unique = list(dict(zip(receipt_texts, range(n), strict=True)).values())
    out = {
        "mentions": n,
        "unique_receipt_pairs": len(unique),
        "opposite_receipts": _geometry(np.vstack(back)),
        "equal_stored_vectors": sum(
            np.array_equal(bank[a], bank[b]) for a, b in receipt_texts
        ),
        "gelu_max_abs": float(err.max()),
        "ranking": {},
        "readers": {},
    }
    pos = np.arange(n)
    for stage, idx in (
        ("input", 0),
        ("selected", 1 + selected),
        ("both_receipts", slice(1, 3)),
    ):
        out["ranking"][stage] = {}
        for name, v in top.items():
            diff = v[pos, idx] != top["cosine"][pos, idx]
            out["ranking"][stage][name] = {
                "changed_first": int(diff[..., 0].sum()),
                "changed_order": int(diff.any(-1).sum()),
            }
    for name, value in arm.items():
        hit = (value[:, 0] < 0) == truth
        changed = (value < 0) != (arm["cosine"] < 0)
        chosen = value[pos, 1 + selected] < 0
        summary = _paired(value[:, 1:])
        summary.update(
            unique=_paired(value[unique, 1:]),
            delivered=int((chosen == selected).sum()),
            correct=int((chosen == truth).sum()),
            input_correct=int(hit.sum()),
            input_changes=int(changed[:, 0].sum()),
            selected_changes=int(changed[pos, 1 + selected].sum()),
        )
        if rows[0]["split"] != "prose":
            summary["input_pairs"] = int(hit.reshape(-1, 2, 5).all(1).sum())
            # Order the two original probes by their actual sender, for scoring only.
            original = value[:, 0].reshape(-1, 2, 5).transpose(0, 2, 1).reshape(-1, 2)
            labels = truth.reshape(-1, 2, 5).transpose(0, 2, 1).reshape(-1, 2)
            if not np.all(labels.sum(axis=1) == 1):
                raise ValueError("input reversal mismatch")
            signed = np.take_along_axis(original, labels.argsort(axis=1), axis=1)
            summary["input_positive_separation"] = _paired(signed)[
                "positive_separation"
            ]
        out["readers"][name] = summary
    return out


def run(raw):
    """Replay frozen vectors, model and hard source choices. Return aggregates."""
    capture = load(ROOT / "capture.json")
    if sha(ROOT / "fit.json") != capture["hash"]:
        raise ValueError("changed fit")
    rows, (bank, batches) = load_bank(raw)
    if batches != capture["batches"] or len(bank) != capture["rows"]:
        raise ValueError("changed capture")
    model = load(ROOT / "fit.json")
    old = load(ROOT / "results.json")["held_out"]
    result = {}
    for name, archive in old.items():
        case = _panel([r for r in rows if r["split"] == name], bank, model)
        signal = case["readers"]["field"]
        for key in ("both_correct", "same_sender", "both_reversed"):
            if signal[key] != archive["feedback"][key]:
                raise ValueError("feedback drift")
        hard = archive["exclusion"]["learned_hard"]
        if (
            signal["correct"] != hard["vector_back"]
            or signal["delivered"] != hard["mentions"] - hard["flips"]
        ):
            raise ValueError("return drift")
        result[name] = case
    return result
