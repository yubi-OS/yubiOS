"""Aggregate diagnostics on frozen transfers. No per-vector results leave the replay."""

import math
from collections import Counter

import numpy as np
from q53_data import load, sha
from ssm_cross_evidence import incidence, learned, posterior, reference, topology
from ssm_cross_fit import groups, load_bank
from ssm_cross_panel import ROOT, digest, keys, read_fields, receipt
from ssm_cross_route import SOURCES, Y, unit
from ssm_cross_vectors import packets
from ssm_information import information
from ssm_pi_cuts import triples
from ssm_pi_geometry import _paired
from ssm_pi_support import entropy


def stage_metrics(truth, margin, paired):
    choice = (margin < 0).astype(int)
    table = np.bincount(2 * truth + choice, minlength=4).reshape(2, 2)
    mi = information(table)
    if abs(mi - information(table[:, ::-1])) > 1e-12:
        raise ArithmeticError("relabeling changed MI")
    result = {
        "counts": table.tolist(),
        "correct": int(table.trace()),
        "mi": mi,
        "uncertainty": entropy(table.sum(1) / len(choice)) - mi,
    }
    if paired:
        dyads = choice.reshape(-1, 2, 5)
        hit = (choice == truth).reshape(-1, 2, 5)
        varying = dyads[:, 0] != dyads[:, 1]
        correct = int(hit.all(axis=1).sum())
        reversed_count = int((~hit).all(axis=1).sum())
        if varying.sum() != correct + reversed_count:
            raise ValueError("unpaired probes")
        result.update(
            conditional_bits=float(varying.mean()),
            both_correct=correct,
            both_reversed=reversed_count,
            same_sender=int((~varying).sum()),
        )
    return result


def trace(rows, values, model, archive):
    records = []
    labels = []
    sweeps = {}
    for row, p in zip(rows, values, strict=True):
        src = learned(row, model)
        loss, _, _ = reference(row["facts"])
        margin = np.array(p["scores"]["field_adaptive"])
        for penalty in [0, 1, 2, 4, 8, "hard"]:
            delta, w = posterior(src.g, margin, src.loss, penalty)
            a = incidence(src.g, w)
            t = sweeps.setdefault(str(penalty), Counter())
            t.update(
                journals=1,
                states_bits=entropy(w),
                joint_bits=entropy(a),
                mi_bits=information(a),
                impossible=float(w[loss > 0].sum()),
            )
        if not np.array_equal(delta < 0, src.actor):
            raise ArithmeticError("hard mask")
        for j, slot in enumerate(src.actor):
            records.append(
                [z[0] for z in p["z"][j]]
                + [delta[j], p["lex"][j][slot][0], p["return"][j][slot][0]]
            )
            labels.append(row["facts"][j][0])
    stages = {}
    for name, col in zip(SOURCES, np.asarray(records).T, strict=True):
        v = stage_metrics(np.asarray(labels), col, rows[0]["split"] != "prose")
        if v["correct"] != archive["stages"][name]["correct"]:
            raise ValueError("stage mismatch " + name)
        stages[name] = v
    penalties = {}
    for p, t in sweeps.items():
        if (
            abs(t["impossible"] - archive["exclusion"]["learned_" + p]["mass_bad"])
            > 1e-8
        ):
            raise ArithmeticError("posterior drift")
        penalties[p] = {k: v / t["journals"] for k, v in t.items() if k != "journals"}
    return {"stages": stages, "means": penalties}


def fixed_receiver(ref, anchor):
    """Construct a readout from 16 keys and two opposite reference receipts.

    Each application has just one input vector. The two reference sentences are
    additional evidence and must be distinct from the query being evaluated.
    """
    ref = np.asarray(ref, float)
    anchor = np.asarray(anchor, float)
    if ref.ndim != 2 or len(ref) != 16 or anchor.shape != (2, ref.shape[1]):
        raise ValueError("expected 16 keys and two aligned reference vectors")

    def normalized(x):
        if not np.isfinite(x).all() or np.any(np.linalg.norm(x, axis=-1) < 1e-12):
            raise ValueError("expected finite, nonzero vectors")
        return unit(x)

    direction = normalized(ref).T @ Y / 8
    offset = float((normalized(anchor) @ direction).mean())

    def score(vector):
        x = np.asarray(vector, float)
        if x.shape != direction.shape:
            raise ValueError("expected one query vector")
        return float(normalized(x) @ direction - offset)

    return score


def reference_shift(pairs, names):
    """Supplementary cross-fit. Hold both directions and all duplicate queries together.

    The fold (not a sender label) is fixed by a registry of receipt pairs.
    One common offset per fold comes from both readings of other templates.
    """
    if (
        len(names) != len(set(names))
        or len(names) < 2
        or pairs.shape != (len(names), 2)
    ):
        raise ValueError("need distinct matched references")
    folds = np.empty(len(names), int)
    order = sorted(range(len(names)), key=lambda i: digest("\n".join(names[i])))
    folds[order] = np.arange(len(names)) % 2
    offset = np.empty(len(names))
    for side in [0, 1]:
        offset[folds == side] = pairs[folds != side].mean()
    return pairs - offset[:, None]


def calibration(rows, bank, values, model):
    """Evaluate unique receipts once. Held-out probes receive only other-pair offsets."""
    by_block = {}
    for r, p in zip(rows, values, strict=True):
        block = by_block.setdefault(r["block"], {})
        for i, t in enumerate(r["lines"]):
            names = tuple(receipt(r, t, y) for y in range(2))
            field = [x[0] for x in p["return"][i]]
            if block.setdefault(names, field) != field:
                raise ValueError("inconsistent repeated receipt")
    by_receipt = {}
    fixed = []
    collected = {"cosine": [], "field": []}
    for b in groups(rows):
        ref = unit(np.stack([bank[k] for k in keys(b[0])]).astype(float))
        data = by_block[b[0]["block"]]
        names = list(data)
        q = unit(np.stack([[bank[a], bank[z]] for a, z in names]).astype(float))
        cos = q @ (ref.T @ Y / 8)
        # One fixed reference for the entire registry. The first digest is also
        # part of the previous two-fold design. Exclude both texts from testing.
        first = min(range(len(names)), key=lambda j: digest("\n".join(names[j])))
        read = fixed_receiver(ref, q[first])
        seen = set(names[first])
        for j, pair in enumerate(names):
            if j == first:
                continue
            if seen.intersection(pair):
                raise ValueError("anchor reused as test query")
            fixed.append([*cos[j], read(bank[pair[0]]), read(bank[pair[1]])])

        for key, m in (("cosine", cos), ("field", np.array(list(data.values())))):
            adj = reference_shift(m, names)
            if not np.allclose(np.diff(m), np.diff(adj), rtol=0, atol=1e-12):
                raise ArithmeticError("offset changed separation")
            collected[key].append(np.column_stack([m, adj]))
            if key == "cosine":
                for name, score in zip(names, adj, strict=True):
                    if name in by_receipt:
                        raise ValueError("ambiguous registry")
                    by_receipt[name] = score
    out = {}
    for k, cases in collected.items():
        x = np.vstack(cases)
        item = {}
        for arm, m in (("raw", x[:, :2]), ("other_receipts", x[:, 2:])):
            item[arm] = {**_paired(m), "mean_abs_bias": float(np.mean(abs(m.mean(1))))}
        # Other-registry mean and every possible single balanced pair within block.
        foreign = []
        single = 0.0
        for i, a in enumerate(cases):
            rest = np.vstack(cases[:i] + cases[i + 1 :])[:, :2]
            foreign.append(a[:, :2] - rest.mean())
            offsets = a[:, :2].mean(1)
            hit = (a[:, 0, None] >= offsets) & (a[:, 1, None] < offsets)
            np.fill_diagonal(hit, False)
            single += int(hit.sum()) / (len(a) - 1)
        item["foreign_registry"] = _paired(np.vstack(foreign))
        item["one_other_pair_expected"] = single
        item["blocks_improved"] = sum(
            _paired(a[:, 2:])["both_correct"] > _paired(a[:, :2])["both_correct"]
            for a in cases
        )
        item["blocks_declined"] = sum(
            _paired(a[:, 2:])["both_correct"] < _paired(a[:, :2])["both_correct"]
            for a in cases
        )
        out[k] = item
    a = np.asarray(fixed)
    out["fixed_single_reference"] = {
        "test_pairs": len(a),
        "anchors": len(by_block),
        "raw": _paired(a[:, :2]),
        "calibrated": _paired(a[:, 2:]),
    }
    # Rebind with parsed sites and quantities held fixed, changing only receipt roles.
    results = Counter()
    for r in rows:
        src = learned(r, model["source"])
        choices = []
        for j, line in enumerate(r["lines"]):
            pair = tuple(receipt(r, line, y) for y in range(2))
            a = int(by_receipt[pair][src.actor[j]] < 0)
            results.update(
                delivered=int(a == src.actor[j]), correct=int(a == r["facts"][j][0])
            )
            choices.append([a, *read_fields(r, line)])
        _, ref, _ = reference(r["facts"])
        _, pred, _ = reference(choices)
        results.update(topology(ref, pred))
    out["rebound_cosine"] = results
    return out


def run(raw):
    rows, (bank, batches) = load_bank(raw)
    capture = load(ROOT / "capture.json")
    if (
        sha(ROOT / "fit.json") != capture["hash"]
        or batches != capture["batches"]
        or len(bank) != capture["rows"]
    ):
        raise ValueError("transfer capture mismatch")
    model = load(ROOT / "fit.json")
    archive = load(ROOT / "results.json")["held_out"]
    data = packets(rows, bank, model)
    results = {}
    for split, values in data.items():
        cases = [r for r in rows if r["split"] == split]
        v = trace(cases, values, model["source"], archive[split])
        v["calibration"] = calibration(cases, bank, values, model)
        v["channels"] = triples(cases, values, model["source"])
        if not math.isfinite(v["channels"]["binding"]["effective"]):
            raise ArithmeticError("sender map")
        results[split] = v
    return results
