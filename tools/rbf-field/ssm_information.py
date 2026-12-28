"""Bounded information and score diagnostics for the archived Q63 replay.

The intervention is a specified toy channel. The causal behavior of a text
embedding model remains unknown. No diagnostic participates in candidate selection.
"""

import itertools
import json
import math
import re
from collections import Counter
from pathlib import Path

import numpy as np
from q53_data import load, sha
from q54_decoder import unit
from q55_data import SIZE
from q55_freeze import digest
from q55b_generate import parse
from q63_panel import ROOT

BITS = np.array(list(itertools.product((0, 1), repeat=3)))
CUTS = (((0,), (1, 2)), ((1,), (0, 2)), ((2,), (0, 1)), ((0,), (1,), (2,)))
ARMS = ("q56_29", "q62b_29", "q63_29")


def kl(p, q):
    """Bits. An impossible reference outcome of positive mass costs infinity."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    if p.shape != q.shape or any(
        (v < 0).any() or not np.isclose(v.sum(), 1, rtol=0, atol=1e-10) for v in (p, q)
    ):
        raise ValueError("expected aligned probability laws")
    keep = p > 0
    if (q[keep] == 0).any():
        return math.inf
    return max(0.0, float(p[keep] @ np.log2(p[keep] / q[keep])))


def information(table):
    counts = np.asarray(table, float)
    if counts.ndim != 2 or (counts < 0).any() or not counts.sum() > 0:
        raise ValueError("expected a nonempty joint count table")
    p = counts / counts.sum()
    independent = np.outer(p.sum(1), p.sum(0))
    return kl(p, independent)


def channel(coupled):
    """Direction, polarity and reversal cue. The third bit is internal state."""
    expected = BITS.copy()
    if coupled:
        expected[:, 0] ^= BITS[:, 2]
        expected[:, 2] ^= BITS[:, 1]
    flip = np.array([0.05, 0.10, 0.15])
    return np.prod(
        np.where(expected[:, None, :] == BITS[None, :, :], 1 - flip, flip), axis=2
    )


def cut_channel(t, cut):
    """Uniformly randomize each block's external inputs and marginalize outputs."""
    result = np.ones_like(t, dtype=float)
    for block in cut:
        b = BITS[:, block]
        same = np.all(b[:, None, :] == b[None, :, :], axis=2).astype(float)
        result *= (same / same.sum(axis=1, keepdims=True)) @ t @ same.T
    return result


def intervention(coupled):
    """Use the normalized KL cut for one state, then compare pointwise scores there.

    Uniform intervention and bistochasticity give uniform cause and effect
    baselines. The cut family and selection rule here do not implement IIT 4.0.
    """
    t = channel(coupled)
    state = 2  # 010
    uniform = np.full(8, 1 / 8)
    past, future = t[:, state], t[state]
    cuts = []
    for cut in CUTS:
        tc = cut_channel(t, cut)
        if not (np.allclose(tc.sum(axis=0), 1) and np.allclose(tc.sum(axis=1), 1)):
            raise ValueError("cut lost bistochasticity")
        cost = kl(past, tc[:, state])
        norm = (len(cut) - 1) * min(map(len, cut))
        cuts.append(
            {
                "blocks": [list(a) for a in cut],
                "kl_bits": cost,
                "normalizer": norm,
                "normalized": cost / norm,
            }
        )
    # Resolve numerical ties by catalogue order.
    i = min(range(len(cuts)), key=lambda j: round(cuts[j]["normalized"], 13))
    tc = cut_channel(t, CUTS[i])

    def local(p, q):
        ii = p * np.log2(p / uniform)
        j = int(ii.argmax())
        return {
            "state": BITS[j].tolist(),
            "intrinsic_bits": float(ii[j]),
            "cut_bits": float(p[j] * np.log2(p[j] / q[j])),
        }

    cause, effect = local(past, tc[:, state]), local(future, tc[state])
    return {
        "state": BITS[state].tolist(),
        "effective_bits": kl(past, uniform),
        "cuts": cuts,
        "min_index": i,
        "cause": cause,
        "effect": effect,
        "min_point_bits": min(cause["cut_bits"], effect["cut_bits"]),
    }


def _rank_model(p, offsets):
    """Finite rank likelihood on a disclosed grid, in-sample only."""
    ranks = np.arange(1, len(p) + 1)
    grid = np.arange(301) / 100
    best = None
    for offset in offsets:
        z = -grid[:, None] * np.log(ranks + offset)
        logq = z - np.log(np.exp(z).sum(1, keepdims=True))
        cross = -(logq @ p) / math.log(2)
        j = int(cross.argmin())
        candidate = (float(cross[j]), float(grid[j]), offset)
        best = min(candidate, best) if best is not None else candidate
    return dict(zip(("cross_bits", "exponent", "offset"), best, strict=True))


def _heaps(tokens):
    steps = np.unique(np.rint(np.geomspace(32, len(tokens), 12)).astype(int))
    v = [len(set(tokens[:i])) for i in steps]
    slope, intercept = np.polyfit(np.log(steps), np.log(v), 1)
    return {
        "exponent": float(slope),
        "scale": float(np.exp(intercept)),
        "tokens": steps.tolist(),
        "vocabulary": v,
    }


def sigmoid(x):
    return np.exp(-np.logaddexp(0, -x))


def _context(table, k=5):
    """Population optimum per observed word-context cell, in natural logs."""
    p = table / table.sum()
    rows, cols = p.sum(1), p.sum(0)
    w, c = np.nonzero(table)
    pm = p[w, c]
    pmi = np.log(pm / (rows[w] * cols[c]))
    score = pmi - math.log(k)
    alt = cols**0.75
    alt /= alt.sum()

    def residual(z, q):
        # Absolute expected gradient divided by the cell's total example mass.
        return float(np.max(abs(sigmoid(z) - pm / (pm + k * rows[w] * q[c]))))

    adjusted = score + np.log(cols[c] / alt[c])
    return {
        "pairs": int(table.sum()),
        "observed_cells": len(w),
        "mi_bits": information(table),
        "mean_pmi_bits": float(pm @ pmi / math.log(2)),
        "negatives": k,
        "unigram_residual": residual(score, cols),
        "powered_residual": residual(score, alt),
        "adjusted_residual": residual(adjusted, alt),
    }


def corpus(texts):
    lines = [re.findall(r"[a-z]+|[0-9]+", s.lower()) for s in texts]
    words = [w for line in lines for w in line]
    if len(words) <= 32 or not any(len(line) > 1 for line in lines):
        raise ValueError("need more than 32 tokens and at least one adjacent pair")
    counts = Counter(words)
    vocab = {word: i for i, word in enumerate(sorted(counts))}
    p = np.array(sorted(counts.values(), reverse=True)) / len(words)
    h = float(-p @ np.log2(p))
    nats = float(-p @ np.log(p))
    table = np.zeros((len(vocab), len(vocab)), dtype=int)
    shuffled = np.zeros_like(table)
    rng = np.random.default_rng(6307)
    for line in lines:
        row = [vocab[w] for w in line]
        for t in (table, shuffled):
            if t is shuffled:
                rng.shuffle(row)
            for a, b in itertools.pairwise(row):
                t[a, b] += 1
    return {
        "tokens": len(words),
        "types": len(p),
        "entropy_bits": h,
        "entropy_nats": nats,
        "perplexity": 2**h,
        "perplexity_nats": math.exp(nats),
        "zipf": _rank_model(p, [0]),
        "mandelbrot": _rank_model(p, [0, 0.25, 0.5, 1, 2, 4, 8, 16]),
        "basel_gap": math.pi**2 / 6 - sum(1 / i**2 for i in range(1, len(p) + 1)),
        "heaps": _heaps(words),
        "context": _context(table),
        "shuffled_bits": information(shuffled),
    }


def _read():
    for lock, field in (
        ("audit", "panel"),
        ("lists", "captions"),
        ("lists", "menu"),
        ("choices", "picks"),
        ("choices", "lists"),
    ):
        if load(ROOT / (lock + ".json"))[field] != sha(ROOT / (field + ".json")):
            raise ValueError("changed archive " + field)
    rows = sorted(load(ROOT / "panel.json"), key=lambda r: digest(r["text"]))
    return (
        rows,
        load(ROOT / "captions.json"),
        load(ROOT / "menu.json"),
        load(ROOT / "picks.json"),
    )


def support_loss(table):
    """Uniform on distinct joint outcomes, independent of witness multiplicity."""
    incidence = np.asarray(table, dtype=bool)
    if incidence.ndim != 2 or not incidence.any():
        raise ValueError("expected nonempty support")
    law = incidence / incidence.sum()
    product = np.outer(law.sum(1), law.sum(0))
    return {
        "dependence_bits": kl(law, product),
        "product_invalid_mass": float(product[~incidence].sum()),
    }


def covariance_log_density(delta, cov):
    """General multivariate case for the diagnostic negative control."""
    cov = np.asarray(cov, dtype=float)
    delta = np.asarray(delta, dtype=float)
    if (
        delta.ndim != 1
        or cov.shape != (len(delta), len(delta))
        or not np.all(np.isfinite(delta))
        or not np.all(np.isfinite(cov))
        or not np.allclose(cov, cov.T)
    ):
        raise ValueError("expected compatible symmetric covariance")
    try:
        chol = np.linalg.cholesky(cov)
    except np.linalg.LinAlgError as err:
        raise ValueError("covariance must be positive definite") from err
    z = np.linalg.solve(chol, delta)
    return float(
        -0.5
        * (len(delta) * math.log(2 * math.pi) + 2 * np.log(np.diag(chol)).sum() + z @ z)
    )


def covariance_control():
    delta = np.array([0.1, 0])
    cov = np.array([[1, 0.5], [0.5, 1]])
    choices = (0.01 * cov, cov)
    normalized = [covariance_log_density(delta, a) for a in choices]
    bare = [float(-0.5 * (delta @ np.linalg.solve(a, delta))) for a in choices]
    return {
        "log_densities": normalized,
        "kernels": bare,
        "density_winner": int(np.argmax(normalized)),
        "kernel_winner": int(np.argmax(bare)),
    }


def run():
    rows, captions, menu, picks = _read()
    frames = [parse(t) for t in captions]
    inputs = corpus([r["text"] for r in rows])
    outputs = {}
    for arm in ARMS:
        names = []
        side = np.zeros((2, 2), int)
        mistakes = np.zeros((2, 2), int)
        for row in rows:
            key = digest(row["text"])
            i = menu[key][picks[key][arm]]
            names.append(captions[i])
            gold, f = row["gold"], frames[i]
            if {gold["actor"], gold["recipient"]} != {f["actor"], f["recipient"]}:
                raise ValueError("different participant pair")
            a, b = (int(x["actor"] < x["recipient"]) for x in (gold, f))
            side[a, b] += 1
            mistakes[a ^ b, int(gold["verb"] != f["verb"])] += 1
        outputs[arm] = {
            "corpus": corpus(names),
            "orientation_counts": side.tolist(),
            "correct": int(np.trace(side)),
            "reversed_correct": int(np.trace(side[:, ::-1])),
            "direction_bits": information(side),
            "reversed_bits": information(side[:, ::-1]),
            "error_counts": mistakes.tolist(),
            "error_mi_bits": information(mistakes),
        }
    return {
        "q59_uniform_support": support_loss([[1, 1], [0, 1]]),
        "covariance_control": covariance_control(),
        "independent": intervention(False),
        "coupled": intervention(True),
        "sources": inputs,
        "outputs": outputs,
    }


def _vectors(raw, tag, receipt, texts):
    matrices = []
    for i in range(0, len(texts), SIZE):
        name = tag + str(i)
        block = texts[i : i + SIZE]
        text_hash = digest(
            json.dumps(block, ensure_ascii=False, separators=(",", ":")) + "\n"
        )
        path = Path(raw) / "vectors" / (name + ".f32")
        if [text_hash, sha(path)] != receipt[name]:
            raise ValueError("changed Q63 batch " + name)
        matrices.append(np.fromfile(path, "<f4").reshape(len(block), 1024))
    return unit(np.vstack(matrices))


def log_gaussian(squared_distance, variance, dimensions):
    """Isotropic log density, including its determinant term."""
    if dimensions < 1 or np.any(np.asarray(variance) <= 0):
        raise ValueError("invalid Gaussian")
    return -0.5 * (
        dimensions * np.log(2 * math.pi * variance) + squared_distance / variance
    )


def scores(cos):
    cosine = np.asarray(cos, float)
    angles = np.arccos(np.clip(cosine, -1.0, 1.0)) / math.pi
    sq = 2 * np.maximum(0.0, 1.0 - cosine)
    scale = cosine.std(axis=1, keepdims=True)
    z = (cosine - cosine.mean(axis=1, keepdims=True)) / np.where(scale > 0, scale, 1)
    exact = 0.5 * z * (1 + np.vectorize(math.erf, otypes=[float])(z / math.sqrt(2)))
    approx = 0.5 * z * (1 + np.tanh(math.sqrt(2 / math.pi) * (z + 0.044715 * z**3)))
    return {
        "cosine": cosine,
        "angular": 1 - angles,
        "gaussian_1": log_gaussian(sq, 1 / 1024, 1),
        "gaussian_1024": log_gaussian(sq, 1 / 1024, 1024),
        "sigmoid": sigmoid(z),
        "gelu": exact,
        "gelu_approx": approx,
    }


def private(raw):
    """Transform only raw cosine. This is not a replay of role-adjusted ranks."""
    rows, captions, menu, _ = _read()
    x = _vectors(
        raw, "source", load(ROOT / "lists.json")["source"], [r["text"] for r in rows]
    )
    y = _vectors(raw, "keys", load(ROOT / "choices.json")["keys"], captions)
    ids = np.array([menu[digest(r["text"])] for r in rows])
    frames = [parse(t) for t in captions]
    all_scores = scores(np.stack([y[m] @ v for v, m in zip(x, ids, strict=True)]))
    order = np.argsort(-all_scores["cosine"], axis=1, kind="stable")
    results = {}
    for name, s in all_scores.items():
        ranking = np.argsort(-s, axis=1, kind="stable")
        results[name] = {
            "changed_winner": int(sum(ranking[:, 0] != order[:, 0])),
            "changed_order": int(np.any(ranking != order, axis=1).sum()),
            "facts": sum(
                frames[m[j]] == r["gold"]
                for m, j, r in zip(ids, ranking[:, 0], rows, strict=True)
            ),
        }
    return {
        "observations": len(rows),
        "scores": int(ids.size),
        "ranking": results,
        "gelu_max_abs": float(
            np.max(abs(all_scores["gelu"] - all_scores["gelu_approx"]))
        ),
    }
