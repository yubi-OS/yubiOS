"""G3.2. Recover labelled incidence from signed exponential modes, offline.

A spectrum alone carries no row names. Keep the modes, order and source
labels. Reproducible counts include repeated decks and repeated queries.
"""

import json
from collections import Counter
from functools import lru_cache
from hashlib import sha256

import numpy as np
import q58_challenge
import q58_data
import q58_ledger
import q58v_data
import q58v_partitions
import q58v_worlds
import ssm_incidence as inc
from q57_ledger import SUPPORT
from q58_runtime import SourceIndex
from ssm_phase_joint import MASKS
from ssm_recurrence import _repeat_rule

POWERS = (0, 1, 2, 3, 6, 10)
WEIGHTS = {"hard": 0.0, "finite": float(np.exp(-2)), "uniform": 1.0}


def _err(a, b):
    return float(
        np.max(abs(a - b), initial=0.0) / max(1.0, np.max(abs(b), initial=0.0))
    )


def _modes(a):
    """Symmetric real powers, defining power zero as identity even on the nullspace."""
    eig, q = np.linalg.eigh(a)
    tol = (
        np.finfo(float).eps
        * max(1, len(a))
        * max(1.0, np.max(abs(eig), initial=0.0))
        * 16
    )
    eig[abs(eig) <= tol] = 0
    live = eig != 0
    phase = np.zeros(len(eig), complex)
    phase[live] = np.log(abs(eig[live])) + 1j * np.pi * (eig[live] < 0)
    errors = []
    for n in POWERS:
        values = (
            np.ones(len(eig), complex)
            if n == 0
            else np.where(live, np.exp(n * phase), 0)
        )
        recovered = (q * values) @ q.T
        if n == 1:
            first = recovered.real
        errors.append(_err(recovered, np.linalg.matrix_power(a, n)))
    error = max(errors)
    if not np.isfinite(error) or error > 1e-10:
        raise ArithmeticError("exponential reconstruction")
    return eig, first, (q * abs(eig)) @ q.T, error


def _inspect(m, r):
    n, k = m.shape
    # Columns of P are disjoint normalized row indicators. M=P@small.
    # Repeated rows contribute n-g additional zeros to A and the left Gram.
    # In power zero that omitted subspace acts by identity, not by zero.
    rows, labels, count = np.unique(m, axis=0, return_inverse=True, return_counts=True)
    labels = labels.reshape(-1)
    y = m + (1 - m) * r
    factor = np.sqrt(count.astype(float))
    small = (rows + (1 - rows) * r) * factor[:, None]
    g = len(rows)
    adj = np.block([[np.zeros((g, g)), small], [small.T, np.zeros((k, k))]])
    eig, first, folded, adj_error = _modes(adj)
    left, _, _, left_error = _modes(small @ small.T)
    right, _, _, right_error = _modes(small.T @ small)
    sv = np.linalg.svd(y, compute_uv=False)
    expected = np.sort(np.r_[sv, -sv, np.zeros(abs(n - k))])
    expanded = np.sort(np.r_[eig, np.zeros(n - g)])

    def restore(a):
        return a[:g, g:][labels] / factor[labels, None]

    recovered = restore(first)
    error = max(
        _err(expanded, expected),
        _err(
            np.sort(np.r_[left, np.zeros(n - g)]),
            np.sort(np.r_[sv**2, np.zeros(n - len(sv))]),
        ),
        _err(right, np.sort(np.r_[sv**2, np.zeros(k - len(sv))])),
        _err(recovered, y),
    )
    if not np.isfinite(error) or error > 1e-10:
        raise ArithmeticError("mode multiplicity or row order")
    rank = int((eig > 0).sum())
    if rank != int((left > 0).sum()) or rank != int((right > 0).sum()):
        raise ArithmeticError("inconsistent numerical ranks")
    # Test membership apart from classification at the known mid-level.
    support = recovered > 1e-9
    if not np.array_equal(support, y > 0):
        raise ArithmeticError("lost support")
    decoded = recovered > (1 + r) / 2 if r < 1 else support
    if r < 1 and not np.array_equal(decoded, m):
        raise ArithmeticError("lost label")
    unsigned = restore(folded)
    if np.max(abs(unsigned), initial=0) > 1e-9:
        raise ArithmeticError("absolute spectrum retained off-diagonal links")
    return {
        "rank": rank,
        "zero_modes": n + k - 2 * rank,
        "adjacency_radius": round(float(sv[0]), 10) if len(sv) else 0.0,
        "singular_values": np.round(sv[:rank], 10).tolist(),
        "support_edges": int(support.sum()),
        "added": int((support & ~m).sum()),
        "midpoint_exact": bool(np.array_equal(decoded, m)),
        "phase_free_lost": int((support & (unsigned < 1e-9)).sum()),
        "max_error": max(error, adj_error, left_error, right_error),
    }


def inspect_matrix(m):
    """Inspect binary incidence of any small rectangular shape, including 0×k."""
    a = np.asarray(m)
    if a.shape == (0,):
        a = a.reshape(0, 0)
    if a.ndim != 2 or a.dtype.kind not in "buif" or not ((a == 0) | (a == 1)).all():
        raise ValueError("expected a rectangular binary table")
    a = a.astype(bool)
    return {
        "shape": list(a.shape),
        "edges": int(a.sum()),
        **{k: _inspect(a, r) for k, r in WEIGHTS.items()},
    }


@lru_cache(maxsize=1024)
def _table(codes):
    return inspect_matrix(inc.matrix(codes))


def _audit(source, distinct=None):
    counts = Counter()
    shapes = Counter()
    ranks = {k: Counter() for k in WEIGHTS}
    errors = {k: 0.0 for k in WEIGHTS}
    digest = sha256()
    for identity, labels, codes in source:
        if distinct is not None:
            distinct.add(tuple(codes))
        if len(set(labels)) != len(codes) or len(labels) != len(codes):
            raise ValueError("label collision")
        row = _table(codes)
        digest.update(
            json.dumps((identity, labels, codes), separators=(",", ":")).encode()
            + b"\n"
        )
        counts["tables"] += 1
        counts["rows"] += len(codes)
        counts["edges"] += row["edges"]
        counts["all_zero"] += int(not row["edges"])
        counts["empty_rows"] += int(not codes)
        counts["labelled_exact"] += int(row["hard"]["midpoint_exact"])
        counts["phase_free_lost"] += row["hard"]["phase_free_lost"]
        counts["finite_extra_edges"] += row["finite"]["added"]
        counts["uniform_exact"] += int(row["uniform"]["midpoint_exact"])
        counts["zero_modes"] += row["hard"]["zero_modes"]
        counts["phi_radius"] += int(
            abs(row["hard"]["adjacency_radius"] - inc.PHI) < 1e-9
        )
        shapes[len(codes)] += 1
        for kind in WEIGHTS:
            ranks[kind][row[kind]["rank"]] += 1
            errors[kind] = max(errors[kind], row[kind]["max_error"])
    return {
        "counts": dict(counts),
        "row_histogram": {str(i): v for i, v in sorted(shapes.items())},
        "rank_histogram": {
            k: {str(i): v for i, v in sorted(c.items())} for k, c in ranks.items()
        },
        "max_errors": errors,
        "ordered_table_sha256": digest.hexdigest(),
    }


def _claims(factory):
    for ident, joint in factory():
        yield (ident, *inc.relation(joint))


def _binding(ident, result, target):
    if result["prediction"] != target or not result.get("certificate"):
        raise ValueError(f"unverified source {ident}")
    trials = result["certificate"]["trials"]
    labels = tuple(tuple(u["key_indices"]) for u in trials)
    codes = tuple(sum(1 << int(t) for t in SUPPORT[u["result"]]) for u in trials)
    return ident, labels, codes


def _challenge():
    for wave in (0, 1):
        for i, panel in enumerate(q58_challenge.panel(wave)):
            lines, q = panel["lines"], panel["query"]
            kwargs = {"proposals": panel["premises"]}
            result = q58_ledger.read(lines, q, **kwargs)
            if not q58_ledger.replay(lines, q, result, **kwargs):
                raise ValueError("Q58 challenge")
            yield _binding((wave, i), result, panel["target"])


def _indexed(index, query, target, ident):
    answer = index.answer(query, budget=1024)
    if not index.replay(query, answer, budget=1024):
        raise ValueError("source replay")
    return _binding(ident, answer, target)


def _pools(module):
    worlds, requests, *_ = module.generate() if module is q58_data else module.blocks()
    design = json.loads((module.D / "design.json").read_text())
    for key, obj in (("worlds", worlds), ("queries", requests)):
        original = (
            design[key]
            if module is q58_data
            else design["hashes"]["questions" if key == "queries" else key]
        )
        raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n"
        if sha256(raw.encode()).hexdigest() != original:
            raise ValueError("panel changed")
    for wave, pools in worlds.items():
        for pool, qs in zip(pools, requests[wave], strict=True):
            index = SourceIndex([r["text"] for r in pool] + [q["rule"] for q in qs])
            for question in qs:
                targets = module.CASES[question["family"]][-3:-1]
                for i, (q, gold) in enumerate(
                    zip(question["claims"], targets, strict=True)
                ):
                    yield _indexed(index, q, gold, (question["scenario"], i))


def _worlds():
    for i, row in enumerate(q58v_worlds.panel()):
        index = SourceIndex(row["lines"])
        gold = q58v_worlds.expected(row)[0]
        for j, (q, target) in enumerate(zip(row["queries"], gold, strict=True)):
            yield _indexed(index, q, target, (i, j))


def _partitions():
    for name, block, (lines, qs, positions) in q58v_partitions.cases():
        index = SourceIndex(lines)
        for i, q in enumerate(qs):
            target = "supported" if i % 2 == 0 else "contradicted"
            yield _indexed(index, q, target, (name, block, i))


def streams():
    """Regenerate the eight ordered source streams, keeping every trial label."""
    return {
        "challenge": _challenge(),
        "q58": _pools(q58_data),
        "q58v": _pools(q58v_data),
        "worlds": _worlds(),
        "partitions": _partitions(),
        "pilot": _claims(inc.pilot),
        "journal": _claims(inc.journal),
        "extended": _claims(inc.extended),
    }


def run():
    rules = {}
    for k, m in _repeat_rule().items():
        a = np.asarray(m)
        if not np.array_equal(a, [[1, 1], [1, int(k == "0")]]):
            raise ValueError("Q58 rule drift")
        modes, _, _, error = _modes(a)
        rules[k] = {
            "compatibility_modes": np.round(modes, 10).tolist(),
            "max_error": error,
            "table": inspect_matrix(a),
        }
    explicit = {
        str(m): inspect_matrix(
            [[(m >> i) & 1 for i in (0, 1)], [(m >> i) & 1 for i in (2, 3)]]
        )
        for m in MASKS
    }
    data = streams()
    distinct = set()
    result = {name: _audit(rows, distinct) for name, rows in data.items()}
    return {
        "powers": list(POWERS),
        "zero_fills": WEIGHTS,
        "q58_rule_copies": rules,
        "explicit_masks": explicit,
        "catalogue": result,
        "distinct_supports": len(distinct),
    }
