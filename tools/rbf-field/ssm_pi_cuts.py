"""Three-bit intervention diagnostics for pi_phi.md. No subsystem or structure search."""

import itertools
import math
from collections import Counter
from functools import lru_cache

import numpy as np
from ssm_cross_evidence import costs, grid
from ssm_cross_language import GROUP_TERMS, _groups
from ssm_cross_panel import read_fields
from ssm_information import BITS, CUTS, channel, cut_channel, kl


def directed_masks():
    """Map each of 54 directional assignments to the distinct wires it replaces."""
    masks = set()
    for partition in CUTS:
        groups = [next(i for i, a in enumerate(partition) if j in a) for j in range(3)]
        for directions in itertools.product(("i", "o", "io"), repeat=len(partition)):
            masks.add(
                tuple(
                    (i, j)
                    for i, a in enumerate(groups)
                    for j, b in enumerate(groups)
                    if a != b and ("o" in directions[a] or "i" in directions[b])
                )
            )
    return sorted(masks)


MASKS = directed_masks()


def _intervention_masks():
    # For each output independently average the input over all its severed wires.
    selectors = []
    for mask in [(), *MASKS]:
        per_unit = []
        for j in range(3):
            keep = [i for i in range(3) if (i, j) not in mask]
            matches = np.all(BITS[:, None, keep] == BITS[None, :, keep], axis=2)
            per_unit.append(matches / matches.sum(1, keepdims=True))
        selectors.append(per_unit)
    return np.array(selectors)


AVERAGE = _intervention_masks()


def directed_channels(t):
    unit = np.einsum("ajxy,yj->axj", AVERAGE, t @ BITS)
    law = np.prod(
        np.where(BITS[None, None, :, :], unit[:, :, None, :], 1 - unit[:, :, None, :]),
        axis=3,
    )
    if not np.allclose(law[0], t, atol=1e-12, rtol=0):
        raise ValueError("output units must be independent given input")
    return law[1:]


def _selected(weights, base, baseline, cuts):
    """Select by intrinsic score, breaking ties by the larger positive loss for each cut."""
    possible = (base > 0) & (weights > 0)
    p = base[possible]
    w = weights[possible]
    ii = w * np.log2(p / baseline[possible])
    best = np.isclose(ii, ii.max(), rtol=0, atol=1e-12)
    cut = cuts[:, possible][:, best]
    if np.min(cut) <= 0:
        raise ArithmeticError("randomization cannot erase a positive transition")
    loss = np.max(w[best] * np.maximum(0, np.log2(p[best] / cut)), axis=1)
    loss[loss < 1e-12] = 0
    return float(ii.max()), loss


def evaluate(t):
    """State-specific costs. Use a uniform interventional prior over binary inputs."""
    t = np.asarray(t, float)
    if (
        t.shape != (8, 8)
        or not np.isfinite(t).all()
        or (t < 0).any()
        or not np.allclose(t.sum(1), 1, rtol=0, atol=1e-12)
    ):
        raise ValueError("expected an eight-state channel")
    background = t.mean(0)
    base = np.full(8, 1 / 8)
    early = [cut_channel(t, partition) for partition in CUTS]
    directional = directed_channels(t)
    sizes = np.array([len(mask) for mask in MASKS])
    results = {}
    for s in np.flatnonzero(background > 0):
        # A cut column must itself be normalized. Even a valid TPM need not be bistochastic.
        past = t[:, s] / t[:, s].sum()
        effective = kl(past, base)
        choices = [(effective / 3, effective, "total")]
        for i, (partition, q) in enumerate(zip(CUTS, early, strict=True)):
            cost = kl(past, q[:, s] / q[:, s].sum())
            normalizer = (len(partition) - 1) * min(map(len, partition))
            choices.append((cost / normalizer, cost, str(i)))
        _, cost, partition = min(choices, key=lambda v: (round(v[0], 12), v[1]))
        ic, lc = _selected(
            past, t[:, s], np.full(8, background[s]), directional[:, :, s]
        )
        ie, le = _selected(t[s], t[s], background, directional[:, s, :])
        loss = np.minimum(lc, le)
        idx = min(
            range(len(loss)),
            key=lambda i: (round(loss[i] / sizes[i], 12), -round(loss[i], 12)),
        )
        results[f"{s:03b}"] = {
            "p": float(background[s]),
            "effective": effective,
            "early_cut": partition,
            "early_loss": cost,
            "intrinsic_cause": ic,
            "intrinsic_effect": ie,
            "cut_cause": float(lc[idx]),
            "cut_effect": float(le[idx]),
            "directional": float(loss[idx]),
            "normalized": float(loss[idx] / sizes[idx]),
            "wires": [list(x) for x in MASKS[idx]],
            "zero_cuts": int(sum(loss == 0)),
        }
    return results


def controls():
    # The cyclic shift (r,d,p) is a noisy recurrent positive control.
    ring = channel(False)[np.roll(BITS, 1, axis=1) @ np.array([4, 2, 1])]
    return {
        "masks": len(MASKS),
        "assignments": sum(3 ** len(p) for p in CUTS),
        "copy": evaluate(channel(False)),
        "chain": evaluate(channel(True)),
        "ring": evaluate(ring),
    }


@lru_cache(maxsize=4096)
def _map_stats(mapping):
    rows = evaluate(np.eye(8)[list(mapping)])
    means = {
        k: math.fsum(row["p"] * row[k] for row in rows.values())
        for k in (
            "effective",
            "early_loss",
            "intrinsic_cause",
            "intrinsic_effect",
            "directional",
        )
    }
    entropy = -math.fsum(r["p"] * math.log2(r["p"]) for r in rows.values())
    if abs(means["effective"] - entropy) > 1e-10:
        raise ArithmeticError("deterministic mutual information identity")
    return {
        **means,
        "reachable": len(rows),
        "nonzero": int(means["directional"] > 1e-10),
        "exact": sum(a == b for a, b in enumerate(mapping)),
        "roles": int(np.sum(BITS[list(mapping)] == BITS)),
    }


def _maps(fields, margins, model):
    """Only the vector supplies role evidence. The registry supplies count and sites."""
    g = grid(3)
    # Compute sender-blind permissions, allowing the latent state to choose any
    # common sender inside a group. Do not tell the binding arm who was rendered.
    coef = [model["group"][name] for name in GROUP_TERMS]
    denied = {m: np.dot(x, coef) < 0 for m, x in _groups([0, 0, 0], fields)}
    valid = costs(g, denied, [f[1] for f in fields]) == 0
    signs = 1 - 2 * g.actor[valid]
    m = margins[np.arange(3), BITS]
    logw = g.prior[valid] + 0.5 * m @ signs.T
    w = np.exp(logw - logw.max(1, keepdims=True))
    for name, y in (("separate", m < 0), ("binding", w @ signs < 0)):
        yield name, tuple(map(int, y @ np.array([4, 2, 1])))


def triples(rows, packets, model):
    """Rescore every triple at all eight independent sender assignments."""
    totals = {"separate": Counter(), "binding": Counter()}
    for row, packet in zip(rows, packets, strict=True):
        fields = [read_fields(row, line) for line in row["lines"]]
        margins = np.asarray(packet["return"])[:, :, 0]
        for ids in itertools.combinations(range(len(fields)), 3):
            for arm, mapping in _maps(
                [fields[i] for i in ids], margins[list(ids)], model
            ):
                totals[arm][mapping] += 1
    answer = {}
    for arm, counts in totals.items():
        n = sum(counts.values())
        stats = [(count, _map_stats(x)) for x, count in counts.items()]
        answer[arm] = {
            "triples": n,
            "distinct_maps": len(counts),
            "assignments": 8 * n,
            **{
                k: sum(c * v[k] for c, v in stats)
                for k in ("nonzero", "roles", "exact", "reachable")
            },
            **{
                k: math.fsum(c * v[k] for c, v in stats) / n
                for k in (
                    "effective",
                    "early_loss",
                    "intrinsic_cause",
                    "intrinsic_effect",
                    "directional",
                )
            },
        }
    if answer["separate"]["nonzero"] or answer["separate"]["early_loss"] > 1e-10:
        raise ArithmeticError("independent sender map changed under a cut")
    return answer
