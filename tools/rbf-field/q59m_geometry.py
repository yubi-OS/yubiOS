"""Post-lock diagnostics only. Never filter a proposal or modify a reader.

S2–3 fit a median-bit frame on references only. S4 acts on the captured
source/key Gram matrices. S5 rotates a two-PC plane. S6 checks its variance
gate without fitting a curve. S7–8 count reference visits and permutation
reach. Walsh, dependence and field trajectories use independent per-row
scores, with labels joined only for retrospective comparisons.
"""

import json
import sys
from pathlib import Path

import numpy as np
from nexus_agreement import scatter
from nexus_controls import residuals
from nexus_field import lens, scale
from powers_chart import DEPTH, counts, focus, frame, gallery, rotation
from q53_data import load, sha
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q57_cache import stream
from q59_controls import rho, track
from q59_fusion import POWERS
from q59_transport import orientation, ratio
from q59m_panel import check
from q59m_run import fit, inputs, margins
from q59p_measure import PANEL, ROOT, audit


def prose_targets(folder):
    bank, _ = stream(folder, "prose")
    panel = ROOT / "panel.json"
    if sha(panel) != PANEL:
        raise ValueError("prose panel drift")
    rows = load(panel)
    audit(rows)
    if set(bank) != {r["text"] for r in rows}:
        raise ValueError("prose coverage")
    targets = sorted(
        (r for r in rows if r["gold"] is not None),
        key=lambda r: (r["pair"], r["gold"]["negative"]),
    )
    return unit(np.stack([bank[r["text"]] for r in targets]))


def chart(ref, query, tags, prose):
    """Query order is event, polarity, role, voice, actor position.

    Append prose in affirmative/negative pairs. One reference fit, one
    set of medians, and no prose rows in the matched gallery.
    """
    c = frame(ref, np.vstack((query, prose)))
    end = len(ref) + len(query)
    r, q, other = np.split(c["code"], [len(ref), end])
    plane, native = c["plane"][:end], c["native"][: len(query)]
    n = counts(r)
    depth = focus(n)
    prefix = (q >> (DEPTH - depth)).reshape(-1, 2, 8)
    # Post hoc polarity probe. Choose PC1 orientation using reference labels
    # only. Flipping the bit here changes a chart address, never a vector.
    bit = r >> (DEPTH - 1)
    if len(tags) != len(ref) or not np.isin(tags, (0, 1)).all():
        raise ValueError("invalid reference polarity")
    reverse = np.sum(bit != tags) > len(ref) / 2
    pred = ((q >> (DEPTH - 1)) ^ int(reverse)).reshape(-1, 2, 8)
    prose_pred = ((other >> (DEPTH - 1)) ^ int(reverse)).reshape(-1, 2)
    hits = prose_pred == np.array([0, 1])
    delta = prefix[:, 0] ^ prefix[:, 1]

    def difference(x):
        a = x.reshape(-1, 2, 8, x.shape[-1])
        return float(np.sum((a[:, 0] - a[:, 1]) ** 2))

    total = difference(query)
    return {
        "references": len(ref),
        "queries": len(query),
        "reference_prefixes": n,
        "query_prefixes": counts(q),
        "same_prefix_across_negation": int((prefix[:, 0] == prefix[:, 1]).sum()),
        "posthoc_pc1": {
            "one_means_negative": not bool(reverse),
            "reference_hits": int(np.sum((bit ^ int(reverse)) == tags)),
            "query_hits": int((pred == np.array([0, 1])[:, None]).sum()),
            "prose": {
                "targets": len(prose),
                "hits": int(hits.sum()),
                "affirmative_hits": int(hits[:, 0].sum()),
                "negative_hits": int(hits[:, 1].sum()),
                "both_correct": int(hits.all(1).sum()),
                "both_wrong": int((~hits).all(1).sum()),
                "predicted_negative_by_pair": prose_pred.tolist(),
            },
            "same_prefix_after_pc1_flip": int((delta == 1 << (depth - 1)).sum())
            if depth
            else None,
            "polarity_difference_energy_share": difference(plane[len(ref) :, :1])
            / total
            if total
            else None,
        },
        "plane_variance": float(c["variance"]),
        "curve_gate": bool(c["variance"] >= 0.4),
        "rotation": rotation(plane, native),
        "gallery": gallery(r, q, native, depth),
    }


def field(g, target):
    """Target +1 means the singleton. Match the median chord for each lens."""
    baseline = rho(g)
    out = {}
    for tag, power in POWERS.items():
        z = lens(g, power)
        out[tag] = {
            "rho": float(rho(z).mean()),
            "lower": int((rho(z) < baseline - 1e-12).sum()),
            "matched": track(z, target, scale(g) / scale(z)),
        }
    # These two alternatives preserve every source cosine, unlike a lens.
    fixed = {}
    for tag, matrix in (
        ("original", g),
        ("orthogonal", residuals(g, False)),
        ("aligned", residuals(g, True)),
    ):
        np.testing.assert_array_equal(matrix[:, 0, :10], g[:, 0, :10])
        fixed[tag] = {
            "rho": float(rho(matrix).mean()),
            "direction": track(matrix, target, 1),
            "caption": track(matrix, target, 1, False),
        }
    return {"lens": out, "fixed_cosines": fixed, "max_ratio_error": ratio(g)}


def spectral(scores):
    """Score is positive for the alphabetically first actor, regardless of polarity."""
    x = np.asarray(scores, dtype=float).reshape(-1, 2, 2, 4)
    if not x.size or not np.isfinite(x).all():
        raise ValueError("invalid cube")
    yes, no = x[:, 0], x[:, 1]
    role = np.array([1, -1])[:, None]
    energy = float(np.mean(x * x))
    even, odd = (yes + no) / 2, (yes - no) / 2
    np.testing.assert_allclose(
        np.mean(even**2 + odd**2), energy, rtol=1e-12, atol=1e-14
    )

    # Counterfactual sign reversal of every negative score, with no change
    # to the within-polarity spectrum. The polarity-even and odd parts swap.
    def power(z):
        return abs(np.fft.fft(z.reshape(len(z), 8), norm="forward")) ** 2

    return {
        "cubes": 2 * len(x),
        "affirmative": orientation(yes),
        "negative": orientation(no),
        "affirmative_hits": int((yes * role > 0).sum()),
        "negative_hits": int((no * role > 0).sum()),
        "both_polarities_correct": int(((yes * role > 0) & (no * role > 0)).sum()),
        "role_changes_on_negation": int((yes * no < 0).sum()),
        "polarity_odd_share": float(np.mean(odd**2) / energy) if energy else None,
        "inverted_negative_hits": int((-no * role > 0).sum()),
        "inverted_power_error": float(np.max(abs(power(no) - power(-no)))),
    }


def agreement(cells, predictions):
    """Condition error rates on family, polarity, role, voice and actor position."""
    estimates = np.array(predictions)
    if estimates.shape != (3, len(cells)) or not np.isin(estimates, (-1, 1)).all():
        raise ValueError("expected three signed votes")
    errors = estimates.T != np.array([c[2] for c in cells])[:, None]
    full, diag, expected = scatter(
        [[(cell, *map(int, e)) for cell, e in zip(cells, errors, strict=True)]]
    )
    misses = errors.sum(1)
    split = (misses == 1) | (misses == 2)
    good = misses < 2
    # Flip one uniformly chosen vote with probability 1/2. Only a split
    # can change majority, with unconditional probability 1/3 on that row.
    return {
        "unanimous": int((~split).sum()),
        "wrong_unanimous": int((misses == 3).sum()),
        "independent_wrong_expected": expected,
        "variance_ratio": full / diag if diag else None,
        "majority_correct": int(good.sum()),
        "expected_unanimous_after_noise": float((~split).sum() / 2 + split.sum() / 6),
        "expected_correct_after_noise": float(
            good.sum() + ((misses == 2).sum() - (misses == 1).sum()) / 3
        ),
    }


def reference(folder):
    src, meta = stream(folder, "source")
    if load(folder / "lists.json")["source"] != meta:
        raise ValueError("source drift")
    polarity = {r["text"]: r["gold"]["negative"] for r in load(folder / "panel.json")}
    return unit(np.stack(list(src.values()))), np.array([polarity[t] for t in src])


def report(folders, folder):
    lock = load(folder / "cycle-lock.json")
    if lock["selected"] != sha(folder / "selected.json") or lock["head"] != sha(
        folder / "head.json"
    ):
        raise ValueError("unsealed readers")
    model, _ = fit(folders)
    data, obs, gaps, g, x, *_ = inputs(folder)
    m, _ = margins(model, data, gaps, g, x)
    scores = {
        "q56": gaps["q56"],
        **{k: m[k] for k in ("linear59", "focus", "pooled", "pair_two")},
    }
    panel = load(folder / "panel.json")
    check(panel)
    ids = [digest(r["text"]) for r in panel]
    ix = {o["key"]: i for i, o in enumerate(obs)}
    if len(obs) != len(ids) or set(ids) != set(ix):
        raise ValueError("observation coverage")
    order = np.array([ix[k] for k in ids])
    primary = [obs[i]["frames"][0] for i in order]
    if any(data[2][i] != r["group"] for i, r in zip(order, panel, strict=True)):
        raise ValueError("complete participant pairs required for Walsh audit")
    first = np.array([1 if f["actor"] < f["recipient"] else -1 for f in primary])
    oriented = {k: first * v[order] for k, v in scores.items()}
    selected = load(folder / "selected.json")
    for tag, v in oriented.items():
        picked = [parse(selected[k][tag]) for k in ids]
        sign = np.array([1 if p["actor"] < p["recipient"] else -1 for p in picked])
        if not np.array_equal(sign, np.sign(v)):
            raise ValueError("tie or mismatched reader " + tag)
    cells = [
        (i // 256, r["gold"]["negative"], r["role"], r["voice"], r["position"])
        for i, r in enumerate(panel)
    ]
    refs, tags = zip(*(reference(f) for f in folders), strict=True)
    ref = np.vstack(refs)
    if len(ref) != 1024:
        raise ValueError("incomplete reference")
    role = np.array([row["role"] for row in panel])
    return {
        "chart": chart(ref, x[order], np.concatenate(tags), prose_targets(folder)),
        "field": field(g[order], -role * first),
        "spectral": {k: spectral(v) for k, v in oriented.items()},
        "agreement": {
            "+".join(tags): agreement(cells, [np.sign(oriented[t]) for t in tags])
            for tags in (("q56", "linear59", "focus"), ("q56", "pair_two", "focus"))
        },
    }


if __name__ == "__main__":
    a, b, c, d = map(Path, sys.argv[1:])
    print(json.dumps(report((a, b, c), d), sort_keys=True, indent=2, allow_nan=False))
