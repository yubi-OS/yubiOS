"""Measure signed readouts and the complete S0–S15 route on registered reports."""

from collections import Counter
from functools import lru_cache
from itertools import product

import numpy as np
import ssm_arch_displacement
import ssm_cross_route as route
from ssm_arch_history import ceiling, kernel
from ssm_arch_panel import ORDER
from ssm_arch_reader import paired, paired_test, read_batch, receiver
from ssm_arch_replica import tally
from ssm_cross_evidence import learned, posterior, reference, topology
from ssm_cross_panel import read_fields, receipt

HEAT = (0, 0.125, 0.5, 1, 2)


def _stack(bank, names):
    return np.stack([bank[x] for x in names]).astype(float)


def classify(cases, bank, section):
    scores = []
    bounds = []
    residuals = []
    maxerr = 0.0
    for r in cases:
        keys = _stack(bank, r["keys"])
        anchors = np.stack([_stack(bank, pair) for pair in r["anchors"]])
        q = _stack(bank, np.ravel(r[section]))
        m = read_batch(q, keys, anchors)
        choose = receiver(anchors[0])
        if any(
            choose(x)["sender"] != int(v < 0)
            for x, v in zip(q, m["chord"], strict=True)
        ):
            raise ArithmeticError("single-query prediction mismatch")
        ref = tally(q.reshape(-1, 2, 1024), anchors[0], keys)
        bound = ceiling(m["zero"].reshape(-1, 2))
        if bound != ref["oracle"] or any(
            paired(m[k])["both_correct"] != ref[k] for k in ("zero", "offset", "chord")
        ):
            raise ArithmeticError("independent receipt count mismatch")
        bounds.append(bound)
        scores.append(m)
        sim = route.unit(q) @ route.unit(keys).T
        a = route.unit(anchors[0]) @ route.unit(keys).T
        y = route.Y
        z = (sim[:, y > 0] - sim[:, y < 0]).reshape(-1, 2, 8).mean(1)
        residuals.append(z - z.mean(0))
        for t in HEAT:
            op = kernel(t)
            v = sim @ op @ y / 8
            for name, result in [("zero", v), ("offset", v - (a @ op @ y / 8).mean())]:
                err = np.max(abs(result - np.exp(-2 * t) * m[name]))
                maxerr = max(maxerr, float(err))
                if err > 1e-12 or not np.array_equal(result < 0, m[name] < 0):
                    raise ArithmeticError("unexpected heat effect")
    gram = np.vstack(residuals).T @ np.vstack(residuals)
    all_scores = {
        k: np.stack([s[k] for s in scores]).reshape(len(cases), -1, 2)
        for k in scores[0]
    }

    def summarize(idx):
        group = {k: arr[:, idx] for k, arr in all_scores.items()}
        stats = {k: paired(m) for k, m in group.items()}
        x, y = (group[k] for k in ("offset", "chord"))
        old, new = ((v[:, :, 0] >= 0) & (v[:, :, 1] < 0) for v in (x, y))
        blocks = [
            [int(a.sum()), int(b.sum()), len(a)] for a, b in zip(old, new, strict=True)
        ]
        return {
            "readers": stats,
            "change": paired_test(blocks),
            "gained": int((new & ~old).sum()),
            "lost": int((old & ~new).sum()),
        }

    result = summarize(slice(None))
    result.update(
        hindsight_threshold=sum(bounds),
        threshold_by_block=bounds,
        heat_times=list(HEAT),
        heat_error=maxerr,
        heat_changes=0,
        variance_ratio=float(gram.sum() / np.trace(gram)),
    )
    if section == "originals":
        result["grammar"] = {
            k: summarize(slice(j, None, 4)) for j, k in enumerate(ORDER)
        }
    return result


def journals():
    """Partition the 64 ordered observations into sixteen four-line journals.

    In each context keep two styles together. Every query occurs once.
    """
    for k, h, flip in product(range(4), range(2), range(2)):
        yield np.array(
            [
                16 * ((k + j // 2) % 4)
                + 2 * (4 * h + j)
                + (flip ^ (j // 2 & (k % 2)) ^ (j % 2 & h))
                for j in range(4)
            ]
        )


@lru_cache(maxsize=4096)
def _truth(facts):
    return reference(facts)[1]


def _table(fields, actor):
    return _truth(
        tuple((int(y), n, tuple(s)) for (n, s), y in zip(fields, actor, strict=True))
    )


def _route(r, bank, model, cross, source_checks):
    reg = r["registry"]
    keys = r["keys"]
    original = list(np.ravel(r["originals"]))
    receipts = list(np.ravel(r["receipts"]))
    queries = original + receipts
    n = len(original)
    vectors = _stack(bank, queries)
    ref = _stack(bank, keys)
    anchors = np.stack([_stack(bank, p) for p in r["anchors"]])
    scores = read_batch(vectors, ref, anchors)
    k, _, meta = route.route(ref, vectors)
    obs = route.observe(k, model["field"]).real
    lex = route.observe(route.lexical(keys, queries), model["field"]).real
    if meta["walsh_error"] > 1e-11:
        raise ArithmeticError("Walsh mismatch")
    fields = [read_fields(reg, t) for t in original]
    emitted = np.array(
        [[receipts.index(receipt(reg, t, y)) + n for y in (0, 1)] for t in original]
    )
    labels = np.arange(n) % 2
    ids = list(journals())
    src = np.empty(n)
    for indices in ids:
        row = {**reg, "lines": [original[i] for i in indices]}
        state = learned(row, model["source"])
        src[indices], _ = posterior(state.g, obs[indices, -1], state.loss, "hard")
        if not np.array_equal(src[indices] < 0, state.actor):
            raise ValueError("mask disagreement")
        truth = _table([fields[i] for i in indices], labels[indices])
        source_checks.update(
            journals=1,
            source_exact=int(np.array_equal(state.matrix, truth)),
            source_admits_forbidden=int(np.any(state.matrix & ~truth)),
        )
    arms = {
        "field": obs[:, -1],
        **{name: scores[name] for name in ("offset", "chord", "mix4_nearest")},
    }
    for first, margins in {**arms, "source": src}.items():
        chosen = (margins[:n] < 0).astype(int)
        row = emitted[np.arange(n), chosen]
        for last, decisions in arms.items():
            result = (decisions[row] < 0).astype(int)
            counts = cross.setdefault(first + "_" + last, Counter())
            counts.update(
                mentions=n,
                proposed=int((chosen == labels).sum()),
                preserved=int((result == chosen).sum()),
                delivered=int((result == labels).sum()),
                rescued=int(((chosen != labels) & (result == labels)).sum()),
                damaged=int(((chosen == labels) & (result != labels)).sum()),
            )
            for indices in ids:
                f = [fields[i] for i in indices]
                t = topology(_table(f, labels[indices]), _table(f, result[indices]))
                counts.update(
                    journals=1,
                    all_roles=int(np.array_equal(result[indices], labels[indices])),
                    conditional_tables=t["exact"],
                    partitions=t["partitions"],
                    spectral_collisions=t["collision"],
                )
    # The main S13 route uses the independently learned source mask.
    selected = emitted[np.arange(n), (src < 0).astype(int)]
    trace = np.column_stack(
        (lex[:n], obs[:n], obs[:n, -1], src, lex[selected], scores["chord"][selected])
    )
    # The displacement trial separately follows the proposed vector reader.
    via = emitted[np.arange(n), (scores["chord"][:n] < 0).astype(int)]
    return trace, ref, vectors[:n], labels, vectors[via], anchors[0]


def flow(cases, bank, model):
    cross, source = {}, Counter()
    values = [_route(r, bank, model, cross, source) for r in cases]
    trace, *arrays = [np.stack(rows) for rows in zip(*values, strict=True)]
    stages = {
        k: paired(v)
        for k, v in zip(route.SOURCES, np.moveaxis(trace, -1, 0), strict=True)
    }
    if stages["receiver"]["individual_correct"] != cross["source_chord"]["delivered"]:
        raise ArithmeticError("wrong receipt")
    return {
        "stages": stages,
        "cross": cross,
        "mask": source,
    }, ssm_arch_displacement.run(*arrays)
