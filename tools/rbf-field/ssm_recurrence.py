"""SSM recurrence controls and exact analysis of Q57 report paths.

Ordered path vertices are 0,...,n-1. An observed edge carries a finite
additive score, even if negative. Omitted chords are hard prohibitions.
This module never certifies an event or alters the ledger.
"""

import cmath
import itertools
import math
import operator
from pathlib import Path

import numpy as np
import q57_partition
import q58_ledger
from q53_data import load, sha

DATA = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
PHI = (1 + math.sqrt(5)) / 2
DEPTH = 16
SEED = 570263


def fib(n):
    n = operator.index(n)
    if n < 0:
        raise ValueError("negative index")
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _relative(gap, scale):
    # Every gap is nonpositive. Avoid a float overflow even for negligible mass.
    return -math.inf if gap < -800 * scale else gap / scale


def _log_z(scores, scale):
    # Track the exact maximum and log mass *relative* to that maximum.
    # A single float log Z would lose log(2) for tied scores of size 1e20.
    z = [(0, 0.0), (0, 0.0)]
    for w in scores:
        a, x = z[-1]
        b, y = z[-2]
        b += w
        m = max(a, b)
        x += _relative(a - m, scale)
        y += _relative(b - m, scale)
        z.append((m, max(x, y) + math.log1p(math.exp(-abs(x - y)))))
    return z


def path(n, scores, beta=1.0):
    """Count, optimize and marginalize a Q57 path in O(n) recurrence steps.

    scores[i] is the reward for joining i and i+1. For ties, Q57 favors
    fewer joins, then the first available leftmost join in path order.
    Tempering affects the Gibbs distribution only, not the maximizing score.
    """
    n = operator.index(n)
    scores = tuple(map(float, scores))
    if n < 0 or len(scores) != max(n - 1, 0):
        raise ValueError("need n-1 observed consecutive edges")
    if (
        not math.isfinite(beta)
        or beta < 0
        or not all(math.isfinite(x) and math.isfinite(beta * x) for x in scores)
    ):
        raise ValueError("invalid tempered path")
    ratios = [x.as_integer_ratio() for x in scores]
    scale = max((b for _, b in ratios), default=1)
    scaled = [a * (scale // b) for a, b in ratios]
    opt = [(0, 0)] * (n + 1)
    take = [False] * n
    for i in range(n - 2, -1, -1):
        s, t = opt[i + 2]
        pair = (scaled[i] + s, t - 1)
        take[i] = pair >= opt[i + 1]
        opt[i] = max(pair, opt[i + 1])
    labels = []
    while len(labels) < n:
        i = len(labels)
        label = labels[-1] + 1 if i else 0
        labels.extend([label] * (2 if take[i] else 1))
    num, den = float(beta).as_integer_ratio()
    unit = scale * den
    logits = [x * num for x in scaled]
    prefix = _log_z(logits, unit)
    suffix = _log_z(reversed(logits), unit)
    mode, excess = prefix[n]
    # Include edge i, then independently tile i vertices on the left and
    # n-i-2 on the right. The count remains exact if a marginal underflows.
    marginal = []
    for i, w in enumerate(logits):
        left, a = prefix[i]
        right, b = suffix[n - i - 2]
        gap = _relative(left + w + right - mode, unit)
        marginal.append(math.exp(min(0.0, gap + a + b - excess)))
    return {
        "count": fib(n + 1),
        "labels": labels,
        "best": opt[0][0] / scale,
        "log_Z": mode / unit + excess,
        "join": marginal,
    }


def _partitions(n):
    """All set partitions as restricted growth strings, independent of Q57."""

    def grow(labels, groups):
        if len(labels) == n:
            yield labels
            return
        for j in range(groups + 1):
            yield from grow((*labels, j), max(j + 1, groups))

    return grow((), 0)


def _feasible(n, edges):
    for p in _partitions(n):
        if all(
            p[i] != p[j] or (i, j) in edges
            for i, j in itertools.combinations(range(n), 2)
        ):
            yield p


def _chains():
    counts = []
    for n in range(10):
        chain = {(i, i + 1) for i in range(n - 1)}
        cases = {"path": chain}
        if n >= 4:
            cases.update(cycle=chain | {(0, n - 1)}, star={(0, i) for i in range(1, n)})
        record = {k: sum(1 for _ in _feasible(n, e)) for k, e in cases.items()}
        record["complete"] = sum(1 for _ in _partitions(n))
        if (
            record["path"] != fib(n + 1)
            or n >= 4
            and (record["cycle"] != fib(n - 1) + fib(n + 1) or record["star"] != n)
        ):
            raise ArithmeticError("wrong topology")
        counts.append(record)
    fixture = {(i, i + 1): 1 for i in range(8)}
    triangle = {(9, 10): 4, (10, 11): 3, (9, 11): -1}
    labels, stats = q57_partition.partition(13, fixture | triangle)
    full = counts[9]["path"] * counts[3]["complete"]  # isolate supplies a factor one
    if labels[:9] != path(9, fixture.values())["labels"] or full != 275:
        raise ArithmeticError("original Q57 fixture drift")
    cases = {}
    all_masks = np.array(
        [[int(p[i] == p[i + 1]) for i in range(8)] for p in _feasible(9, fixture)]
    )
    for name, scores in (
        ("unit", [1] * 8),
        ("variable", [3, 4, 3, 1, 1, 1, 1, 1]),
        ("mixed", [3, -2, 0, 1, 2, 1, -1, 3]),
    ):
        edges = {(i, i + 1): w for i, w in enumerate(scores)}
        _, solver = q57_partition.partition(9, edges)
        exact = path(9, scores)
        utilities = all_masks @ np.asarray(scores)
        if max(utilities) != exact["best"]:
            raise ArithmeticError("MAP mismatch")
        metrics = []
        for beta in (0, 1, 4):
            result = path(9, scores, beta)
            mass = np.exp(beta * utilities)
            if not math.isclose(
                math.log(mass.sum()), result["log_Z"], abs_tol=1e-12
            ) or not np.allclose(
                mass @ all_masks / mass.sum(), result["join"], atol=1e-12, rtol=0
            ):
                raise ArithmeticError("partition mass mismatch")
            metrics.append(
                {
                    "beta": beta,
                    "log_Z": result["log_Z"],
                    "mass_of_one_winner": math.exp(
                        beta * exact["best"] - result["log_Z"]
                    ),
                    "join": result["join"],
                }
            )
        cases[name] = {
            "scores": scores,
            "q57": solver,
            "best": exact["best"],
            "labels": exact["labels"],
            "gibbs": metrics,
        }
    return {
        "counts_indexed_by_n": counts,
        "fixture": {"labels": labels, "solver": stats, "all_partitions": full},
        "path_cases": cases,
    }


def _repeat_rule():
    """Rebuild the one-scope support from verified exact totals 0 or 3."""
    forward = "On Monday morning at North, Aria sent exactly 3 maps to June."
    reverse = "On Monday morning at North, June sent exactly 3 maps to Aria."
    rule = (
        "On Monday morning at North, there was at most one shipment "
        "of maps between Aria and June."
    )
    support = {}
    for copies in (0, 1, 2, 6):
        observed = [[0, 0], [0, 0]]
        for i, j in itertools.product((0, 1), repeat=2):
            lines = [forward.replace("3", str(i * 3)), reverse.replace("3", str(j * 3))]
            lines.extend([rule] * copies)
            result = q58_ledger.read(lines, reverse)
            if (
                not q58_ledger.replay(lines, reverse, result)
                or result["prediction"]
                not in {"supported", "contradicted", "inconsistent"}
                or sum(result["bindings"].values()) != 1
            ):
                raise ArithmeticError("rule replay")
            observed[i][j] = int(result["prediction"] != "inconsistent")
        support[str(copies)] = observed
    return support


def _transfer():
    c = np.array([[1, 1], [1, 0]], dtype=object)
    b = np.array([[1, 1], [0, 1]], dtype=object)
    out = []
    for n in range(1, 33):
        power = np.linalg.matrix_power(c, n)
        if (
            power.tolist() != [[fib(n + 1), fib(n)], [fib(n), fib(n - 1)]]
            or np.linalg.matrix_power(b, n).tolist() != [[1, n], [0, 1]]
            or not np.array_equal(np.linalg.matrix_power(b @ b.T, n), power @ power)
        ):
            raise ArithmeticError("integer power")
        if n <= 10:
            out.append(power.tolist())
    ledger = _repeat_rule()
    for k, observed in ledger.items():
        if observed != ([[1, 1], [1, 1]] if k == "0" else c.tolist()):
            raise ArithmeticError("repeated evidence changed compatibility")
    reach = c.astype(bool) @ c.astype(bool)
    return {
        "powers_1_to_10": out,
        "checked_through": 32,
        "ledger_support_by_rule_copies": ledger,
        "two_steps_boolean": reach.tolist(),
        "same_scope_conjunction": np.logical_and(
            c.astype(bool), c.astype(bool)
        ).tolist(),
        "two_step_witnesses": int((c @ c).sum()),
    }


def _controls():
    # Keep the exact alternating numerator separate from floating cancellation.
    forms = {"exp": [], "trig": []}
    precision = {}
    for n in range(1, 65):
        a, b = fib(n + 1), fib(n)
        if a * a - a * b - b * b != (-1) ** n or a * a + b * b != fib(2 * n + 1):
            raise ArithmeticError("Cassini")
        forms["exp"].append(
            (
                math.exp(n * math.log(PHI))
                - cmath.exp(-n * math.log(PHI) + 1j * n * math.pi)
            )
            / math.sqrt(5)
        )
        forms["trig"].append(
            ((2 * math.cos(math.pi / 5)) ** n - (2 * math.cos(3 * math.pi / 5)) ** n)
            / math.sqrt(5)
        )
        for dtype in (np.float32, np.float64):
            x, y = dtype(a), dtype(b)
            q = x * x - x * y - y * y
            norm = x * x + y * y
            u, v = (x * x - y * y) / norm, (dtype(2) * x * y) / norm
            tests = {
                "direct": q,
                "twofold": u - dtype(0.5) * v,
                "exact_then_divide": dtype((-1) ** n / fib(2 * n + 1)),
            }
            record = precision.setdefault(dtype.__name__, {k: None for k in tests})
            for k, value in tests.items():
                if record[k] is None and value * (-1) ** n <= 0:
                    record[k] = n
    powers = [PHI**j for j in range(65)]
    s = math.fsum(powers) / PHI**65
    return {
        "cassini_checked_to": 64,
        "first_sign_failure": precision,
        "normalized_first_ten": [(-1) ** n / fib(2 * n + 1) for n in range(1, 11)],
        "binet_max_relative_error": {
            k: max(abs(x - fib(i)) / fib(i) for i, x in enumerate(v, 1))
            for k, v in forms.items()
        },
        "ratio_n64": fib(65) / fib(64),
        "mobius_fixed_residual": max(abs(1 + 1 / x - x) for x in (PHI, -1 / PHI)),
        "normalized_sum_N64": s,
        "limit": 1 / (PHI - 1),
        "increment_relative_residual": max(
            abs((powers[i + 1] - powers[i]) / powers[i - 1] - 1) for i in range(1, 64)
        ),
        "fractional_step": 1 - 1 / PHI,
        "growth_by_constant_log_weight": {
            str(x): (1 + math.sqrt(1 + 4 * math.exp(x))) / 2 for x in (-1, 0, 1)
        },
    }


def _empirical_links():
    """Illustrative single-edge reweighting of archived calls, no calibration fit."""
    rows = load(DATA / "q63/identity.json")["rows"]
    result = {}
    for reader in ("joint", "local", "q63"):
        outcomes = []
        for beta in (0, 1, 4):
            losses = []
            resolved = correct = forced = false_on_unknown = 0
            for row in rows:
                score = {"same": 1, "unknown": 0, "distinct": -1}[row[reader]]
                p = path(2, [score], beta)
                mass = p["join"][0]
                decision = "same" if p["labels"] == [0, 0] else "distinct"
                alternative = (
                    "same" if mass > 0.5 else "distinct" if mass < 0.5 else "unknown"
                )
                if row["identity"] == "unknown":
                    false_on_unknown += alternative != "unknown"
                else:
                    resolved += alternative != "unknown"
                    correct += alternative == row["identity"]
                    forced += decision == row["identity"]
                    losses.append((mass - int(row["identity"] == "same")) ** 2)
            outcomes.append(
                {
                    "beta": beta,
                    "determinate": len(losses),
                    "forced_correct": forced,
                    "calls_on_determinate": resolved,
                    "correct_calls": correct,
                    "false_resolutions": false_on_unknown,
                    "mean_squared_error": math.fsum(losses) / len(losses),
                }
            )
        result[reader] = outcomes
    return {
        "reports": len(rows),
        "forced_calls_on_unknown": len(rows) - len(losses),
        "models": result,
    }


def _profile(words):
    words = np.asarray(words, dtype=np.int64)
    if words.ndim != 1 or not len(words) or words.min() < 0 or words.max() >= 2**DEPTH:
        raise ValueError("bad prefix codes")
    counts = np.array([len(np.unique(words >> (DEPTH - i))) for i in range(DEPTH + 1)])
    gains = np.log2(counts[1:] / counts[:-1])
    bad = np.flatnonzero(gains < 0.5)
    return {
        "occupied": counts.tolist(),
        "bits": gains.tolist(),
        "half_bit_depth": int(bad[0]) if len(bad) else DEPTH,
        "violations": int(np.count_nonzero(words & (words >> 1))),
    }


def _controls_for_codes(bits):
    """All controls have the same number of rows as the observed matrix."""
    r = np.random.default_rng(SEED)
    n = len(bits)
    full = np.arange(2**DEPTH)
    legal = full[(full & (full >> 1)) == 0]
    weights = 2 ** np.arange(DEPTH - 1, -1, -1)
    observed = _profile(bits @ weights)
    # Learn the allowed pair support separately at every depth, including
    # both 0/1 orders. An occupied (1,1) defeats a hard Fibonacci rule.
    observed["allowed_pairs"] = [
        sorted(set((2 * bits[:, i].astype(int) + bits[:, i + 1]).tolist()))
        for i in range(DEPTH - 1)
    ]
    summary = {}
    for name in ("shuffle", "uniform_words", "uniform_no_11"):
        records = []
        for _ in range(32):
            if name == "shuffle":
                words = r.permuted(bits, axis=0) @ weights
            else:
                words = r.choice(full if name == "uniform_words" else legal, size=n)
            records.append(_profile(words))
        depth = [q["half_bit_depth"] for q in records]
        summary[name] = {
            "min_depth": min(depth),
            "max_depth": max(depth),
            "mean_depth": sum(depth) / len(depth),
            "mean_occupied": np.mean([q["occupied"] for q in records], axis=0).tolist(),
            "mean_violations": sum(q["violations"] for q in records) / len(records),
        }
    return {"rows": n, "measured": observed, "controls": summary}


def _vectors(folder, receipt, size):
    batches = []
    for name in sorted(
        receipt, key=lambda s: int(s.lstrip("abcdefghijklmnopqrstuvwxyz"))
    ):
        f = folder / (name + ".f32")
        if sha(f) != receipt[name][1]:
            raise ValueError("incorrect embedding batch " + name)
        batches.append(np.fromfile(f, dtype="<f4").reshape(-1, 1024))
    x = np.vstack(batches).astype(np.float64)
    if (
        len(x) != size
        or not np.isfinite(x).all()
        or np.any(np.linalg.norm(x, axis=1) == 0)
    ):
        raise ValueError("invalid vector rows")
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def embedding_prefixes(raw):
    """Use all 1,024 coordinates. Only the prefix diagnostic projects to 16 PCs."""
    folder = Path(raw) / "vectors"
    x = _vectors(folder, load(DATA / "q62/fit.json")["batches"], 5376)
    z = _vectors(folder, load(DATA / "q63/lists.json")["source"], 2560)
    mu = x.mean(axis=0)
    x -= mu
    z -= mu
    # Resolve eigenvector sign by the largest loading, using references only.
    _, v = np.linalg.eigh(x.T @ x)
    basis = v[:, -DEPTH:][:, ::-1]
    basis *= np.sign(basis[np.abs(basis).argmax(axis=0), np.arange(DEPTH)])
    scores = x @ basis
    thresholds = np.median(scores, axis=0)
    return {
        "seed": SEED,
        "replicates": 32,
        "reference": _controls_for_codes(scores > thresholds),
        "test": _controls_for_codes(z @ basis > thresholds),
    }


def run(raw=None):
    words = np.arange(2**DEPTH)
    exact = _profile(words[(words & (words >> 1)) == 0])
    if exact["occupied"] != [fib(i + 2) for i in range(DEPTH + 1)]:
        raise ArithmeticError("constrained alphabet drift")
    results = {
        "growth": {
            "depth": DEPTH,
            "unrestricted": _profile(words),
            "constrained": exact,
            "asymptotic_bits": math.log2(PHI),
        },
        "chains": _chains(),
        "transfer": _transfer(),
        "controls": _controls(),
        "archived_links": _empirical_links(),
    }
    if raw is not None:
        results["embedding_prefixes"] = embedding_prefixes(raw)
    return results
