"""Exact checks on event grouping, claim truth and directional exclusion.

The structural audit receives only complete, finite source bundles. A soft
reader never removes a world from the authoritative logical support.
"""

import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from itertools import combinations, permutations, product
from math import exp, log, pi, sqrt
from pathlib import Path

import numpy as np
import q59_joint
from q59d_reader import complete

PHI = (1 + sqrt(5)) / 2
PILOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q59/joint.json"
VERDICT = ("inconsistent", "contradicted", "supported", "unknown")


@lru_cache(maxsize=8)
def blocks(n):
    """Partition by the set containing the first remaining report."""

    def subsets(ids):
        if not ids:
            yield ()
            return
        first, *rest = ids
        for k in range(len(rest) + 1):
            for chosen in combinations(rest, k):
                for tail in subsets(tuple(i for i in rest if i not in chosen)):
                    yield ((first, *chosen), *tail)

    if not 1 <= n <= 6:
        raise ValueError("finite audit has one to six reports")
    return tuple(
        (
            "".join(
                str(next(j for j, g in enumerate(groups) if i in g)) for i in range(n)
            ),
            groups,
        )
        for groups in subsets(tuple(range(n)))
    )


def envelope(records, limits, amount=3):
    """Assign sites *after* forming occurrence blocks.

    Each record gives (possible sites, direction, exact directed total).
    The target claims amount units in direction 1 at site 0. Distinct blocks
    require distinct positive integral witnesses. There may be unmentioned ones.
    """
    if (
        type(amount) is not int
        or amount <= 0
        or any(
            not sites or d not in (0, 1) or type(q) is not int or q <= 0
            for sites, d, q in records
        )
    ):
        raise ValueError("expected positive totals and nonempty site domains")
    out = set()
    for label, groups in blocks(len(records)):
        options = []
        for group in groups:
            if len({tuple(records[i][1:]) for i in group}) != 1:
                break
            sites = set.intersection(*(set(records[i][0]) for i in group))
            if not sites:
                break
            d, q = records[group[0]][1:]
            options.append([(s, d, q) for s in sites])
        else:
            for trial in product(*options):
                totals = {}
                used = set()
                counts = Counter()
                for site, d, q in trial:
                    cell = (site, d)
                    counts[cell] += 1
                    if (
                        (site in limits and site in used)
                        or totals.setdefault(cell, q) != q
                        or counts[cell] > q
                    ):
                        break
                    used.add(site)
                else:
                    if (0, 1) in totals:
                        out.add((label, totals[0, 1] == amount))
                    else:
                        out.add((label, False))
                        if 0 not in limits or 0 not in used:
                            out.add((label, True))
    return tuple(sorted(out))


def legacy(facts, limited):
    records = [(((0,), (1,), (0, 1))[f // 2], f % 2, 3) for f in facts]
    return envelope(records, {i for i, x in enumerate(limited) if x})


def relation(joint):
    """Keyed two-column incidence, keeping false and true distinct."""
    rows = Counter()
    for p, t in joint:
        rows[p] |= 1 << int(t)
    names = tuple(sorted(rows))
    return names, tuple(rows[k] for k in names)


def matrix(codes):
    return np.asarray([[(c & 1), (c >> 1)] for c in codes], dtype=int).reshape(-1, 2)


def pack(joint):
    """Encode each partition and its truth mask as one labelled row."""
    names, codes = relation(joint)
    return json.dumps(
        list(zip(names, codes, strict=True)), separators=(",", ":")
    ).encode()


def unpack(data):
    rows = json.loads(data)
    if any(
        type(c) is not int or c not in (1, 2, 3) or not isinstance(k, str)
        for k, c in rows
    ) or len({k for k, c in rows}) != len(rows):
        raise ValueError("invalid row")
    return tuple(sorted((p, bool(t)) for p, c in rows for t in (0, 1) if c & (1 << t)))


def witnesses(joint):
    labels, codes = relation(joint)
    return [
        (labels[i], labels[j])
        for i, j in combinations(range(len(codes)), 2)
        if (codes[i] == 3) != (codes[j] == 3)
    ]


def pilot():
    """Check every source deck against the partition-first oracle."""
    counts = Counter()
    for facts in product(range(6), repeat=3):
        cache = {}
        for n, s in product(range(3), repeat=2):
            bounds = (n == 0, s == 0)
            if bounds not in cache:
                cache[bounds] = legacy(facts, bounds)
            target = cache[bounds]
            for tail in permutations((n, s + 3, 6)):
                row = facts + tail
                name, parts, actual = q59_joint.solve(q59_joint.render(row))
                support = sum(1 << int(t) for t in {t for _, t in target})
                if (
                    actual != target
                    or name != VERDICT[support]
                    or parts != relation(target)[0]
                ):
                    raise AssertionError(row)
                counts[name] += 1
                yield row, target
    if counts != json.loads(PILOT.read_text())["claim"]:
        raise AssertionError("pilot status drift")


def journal():
    """Exhaust the two, three and four report complete Q59 journals."""
    for n in (2, 3, 4):
        for facts in product(range(6), repeat=n):
            for bounds in product((False, True), repeat=2):
                expected = legacy(facts, bounds)
                if complete(facts, bounds) != expected:
                    raise AssertionError((facts, bounds))
                yield (facts, bounds), expected


DOMAINS = ((0,), (1,), (2,), (0, 1), (1, 2))
PATTERNS = (
    ((1, 1, 2, 2), (1, 1, 1, 1), "dispatched"),
    ((2, 2, 1, 1), (1, 1, 0, 0), "routed"),
)


def phrases(sites, d, q, verb):
    """Two held-out, controlled renderings of a site-specific *total*."""
    sender, recipient = ("Elke", "Toma") if d else ("Toma", "Elke")
    loc = " or ".join("NSE"[i] for i in sites)
    units = "crate" if q == 1 else "crates"
    return (
        f"At {loc}, {sender} {verb} exactly {q} {units} to {recipient}.",
        f"The total {verb} by {sender} to {recipient} at {loc} was {q} {units}.",
    )


@lru_cache(maxsize=100)
def parse_line(text):
    a = re.fullmatch(r"At (.+), (\w+) (\w+) exactly (\d+) crates? to (\w+)\.", text)
    b = re.fullmatch(
        r"The total (\w+) by (\w+) to (\w+) at (.+) was (\d+) crates?\.", text
    )
    if a:
        site, sender, verb, num, _ = a.groups()
    elif b:
        verb, sender, _, site, num = b.groups()
    else:
        raise ValueError("unsupported line")
    sites = tuple("NSE".index(s) for s in site.split(" or "))
    d = int(sender == "Elke")
    if (
        sites not in DOMAINS
        or verb not in ("dispatched", "routed")
        or int(num) not in (1, 2)
        or text not in phrases(sites, d, int(num), verb)
    ):
        raise ValueError("outside the control grammar")
    return sites, d, int(num)


def worlds(q, d, limits):
    """Invert a second oracle, indexing physical witnesses by all matching domains.

    A positive aggregate of one or two has respectively one or one-to-two
    occurrences. A queried but unreported direction can take total zero or two.
    """
    answers = defaultdict(set)
    cells = sorted({(site, sign) for sign in d for site in range(3)})
    states = []
    for site, sign in cells:
        totals = {v for v, s in zip(q, d, strict=True) if s == sign}
        if (site, sign) == (0, 1):
            totals.add(2)
        states.append(
            [(0, 0)] + [(t, count) for t in sorted(totals) for count in range(1, t + 1)]
        )
    for trial in product(*states):
        values = dict(zip(cells, trial, strict=True))
        if any(
            sum(n for (s, _), (_, n) in values.items() if s == site) > 1
            for site in limits
        ):
            continue
        choices = [
            [
                (s, sign, i)
                for (s, sign), (total, count) in values.items()
                if sign == direction and v == total
                for i in range(count)
            ]
            for v, direction in zip(q, d, strict=True)
        ]
        for occurrences in product(*choices):
            ids = {}
            label = "".join(str(ids.setdefault(w, len(ids))) for w in occurrences)
            truth = values[0, 1][0] == 2
            possible = [
                [domain for domain in DOMAINS if site in domain]
                for site, _, _ in occurrences
            ]
            for domains in product(*possible):
                answers[domains].add((label, truth))
    return answers


def extended():
    """Four reports, three sites, all stated caps, variable totals and witnesses."""
    for q, d, verb in PATTERNS:
        for limit in product((False, True), repeat=3):
            sites = tuple(i for i, v in enumerate(limit) if v)
            oracle = worlds(q, d, sites)
            for domains in product(DOMAINS, repeat=4):
                records = list(zip(domains, d, q, strict=True))
                lines = [phrases(*r, verb)[i % 2] for i, r in enumerate(records)]
                read = [parse_line(t) for t in lines]
                value = envelope(read, sites, 2)
                if records != read or set(value) != oracle[domains]:
                    raise AssertionError((lines, sites, value, oracle[domains]))
                yield (lines, sites), value


def mask(values, threshold):
    return tuple(int(a > threshold) + 2 * int(b > threshold) for a, b in values)


@lru_cache(maxsize=512)
def transport(codes):
    """Two truth columns, with zero columns retained and row names external."""
    if not codes:
        return {
            "separate": (),
            "full_svd": (),
            "rank_one_support": (),
            "rank_one_half": (),
        }
    a = matrix(codes)
    separate = (int(any(a[:, 0])) + 2 * int(any(a[:, 1])),) * len(a)
    u, s, vh = np.linalg.svd(a, full_matrices=False)
    full = (u * s) @ vh
    x, y, z = (codes.count(i) for i in (1, 2, 3))
    if not np.allclose(full, a, rtol=0, atol=1e-12) or round(
        np.prod(s) ** 2 if len(s) == 2 else 0
    ) != x * y + z * (x + y):
        raise AssertionError("Gram invariant")
    # For repeated singular values choose the false column first by convention.
    first = (
        a * np.array([1, 0]) if x == y and z == 0 else np.outer(s[0] * u[:, 0], vh[0])
    )
    return {
        "separate": separate,
        "full_svd": mask(full, 0.5),
        "rank_one_support": mask(first, 1e-10),
        "rank_one_half": mask(first, 0.5 + 1e-10),
    }


def profile(x, y, z):
    a = matrix((1,) * x + (2,) * y + (3,) * z)
    sv = np.linalg.svd(a, compute_uv=False)
    tr = len(a)
    bary = np.ones((tr, 2), dtype=int)

    def walks(m):
        # A^10 is block diagonal for every bipartite adjacency matrix.
        return int(
            np.linalg.matrix_power(m.T @ m, 5).sum()
            + np.linalg.matrix_power(m @ m.T, 5).sum()
        )

    modes = np.linalg.eigvalsh(
        np.block([[np.zeros((tr, tr)), a], [a.T, np.zeros((2, 2))]])
    )
    return {
        "false_only": x,
        "true_only": y,
        "both": z,
        "edges": int(a.sum()),
        "added": x + y,
        "walks10": [walks(a), walks(bary)],
        "det_gram": x * y + z * (x + y),
        "projected_det_gram": 0,
        "rank": int(np.linalg.matrix_rank(a)),
        "complete_rank": int(np.linalg.matrix_rank(bary)),
        "witnesses": z * (x + y),
        "contrast_minors": x * y,
        "singular": np.round(sv, 10).tolist(),
        "complete_singular": np.round(
            np.linalg.svd(bary, compute_uv=False), 10
        ).tolist(),
        "whole_golden": bool(np.allclose(sv, [PHI, 1 / PHI], rtol=0, atol=1e-10)),
        "adjacency_extremes": np.round([modes[0], modes[-1]], 10).tolist(),
    }


def soften(penalty):
    """Penalty is dimensionless, Delta/tau. Infinite means a hard mask."""
    if not penalty >= 0:
        raise ValueError("nonnegative penalty required")
    r = exp(-penalty)
    gap = sqrt((1 - r) ** 2 + 4)
    return {
        "r": r,
        "positive": (1 + r + gap) / 2,
        "negative": (1 + r - gap) / 2,
        "algebraic_rank": 1 if penalty == 0 else 2,
        "logical_support": 3 if penalty == float("inf") else 4,
        "forbidden_mass": r / (3 + r),
    }


def soft_scores(trials):
    """Assess one-step recognition after a grouping is supplied.

    The first direction is a deliberately crude prior. Use either 3:1 odds
    or a stress log-odds of six. Scores never authorize logical exclusion.
    """
    out = {}
    for d in (0, 1, 2, 4, float("inf")):
        row = soften(d)
        row["conditional_rows"] = len(trials)
        row["unknown_instead_of_forced"] = len(trials) if d != float("inf") else 0
        row["rank_test"] = {}
        for strength in (log(3), 6.0):
            # codes 1 and 2 allow only false or true, respectively.
            correct = 0
            for prior, code in trials:
                score_false = 0.0 if code & 1 else -d
                score_true = (
                    strength * (2 * prior - 1)
                    if code & 2
                    else strength * (2 * prior - 1) - d
                )
                correct += bool(code & 2) == (score_true > score_false)
            row["rank_test"]["odds_3" if strength < 2 else "log_odds_6"] = correct
        out[str(d)] = row
    return out


def audit(factory):
    profiles = Counter()
    status = Counter()
    counters = defaultdict(Counter)
    examples = {}
    trials = []
    digest = sha256()
    for source, joint in factory():
        packed = pack(joint)
        restored = unpack(packed)
        if restored != joint:
            raise AssertionError("incidence round trip")
        labels, codes = relation(restored)
        status["bundles"] += 1
        status["exact_packets"] += restored == joint
        status["inconsistent"] += not codes
        status["labelled_rows"] += len(codes)
        status["permitted_edges"] += len(joint)
        for mode, guess in transport(codes).items():
            tally = counters[mode]
            tally["exact_bundles"] += guess == codes
            for p, q in zip(codes, guess, strict=True):
                tally["correct_conditional_answers"] += p == q
                tally["false_edges"] += (q & ~p).bit_count()
                tally["lost_edges"] += (p & ~q).bit_count()
        if len(set(codes)) < 2:
            continue
        status["coupled"] += 1
        x, y, z = (codes.count(i) for i in (1, 2, 3))
        observed = witnesses(joint)
        if len(observed) != z * (x + y):
            raise AssertionError("minor count")
        profiles[x, y, z] += 1
        status["minors"] += len(observed)
        status["coupled_with_witness"] += bool(observed)
        status["coupled_without_witness"] += not observed
        status["whole_three_edge"] += bool(observed) and len(codes) == 2
        status["opposite_singleton_minors"] += x * y
        key = (
            "whole"
            if len(codes) == 2 and observed
            else "local"
            if observed
            else "absent"
        )
        examples.setdefault(
            key,
            {
                "input": source,
                "labels": labels,
                "truth_masks": codes,
                "witnesses": observed,
            },
        )
        digest.update(
            json.dumps(
                [source, labels, codes, observed], separators=(",", ":")
            ).encode()
            + b"\n"
        )
        if factory is pilot:
            trials.extend((source[0] % 2, c) for c in codes if c != 3)
    out = {
        "counts": dict(status),
        "readback": {k: dict(v) for k, v in counters.items()},
        "profiles": [
            dict(n=n, **profile(*shape)) for shape, n in sorted(profiles.items())
        ],
        "examples": examples,
        "witness_sha256": digest.hexdigest(),
    }
    if trials:
        out["soft"] = soft_scores(trials)
    return out


def spectrum():
    """Closed-form checks use ordinary products only when counting paths."""
    c = np.array([[1, 1], [1, 0]], dtype=np.int64)
    b = np.array([[1, 1], [0, 1]], dtype=np.int64)
    eye = np.eye(2, dtype=np.int64)
    projected = np.ones_like(c)

    def adjacency(m):
        zero = np.zeros_like(m)
        return np.block([[zero, m], [m.T, zero]])

    path, cycle = adjacency(b), adjacency(projected)
    a = np.linalg.eigvalsh(path)
    d = np.linalg.eigvalsh(cycle)
    expected = np.sort([2 * np.cos(k * pi / 5) for k in range(1, 5)])
    free = np.sort([2 * np.cos(k * pi / 2) for k in range(4)])
    if not np.allclose(a, expected) or not np.allclose(d, free):
        raise AssertionError("spectral boundary")
    if not np.array_equal(c @ c, c + eye) or not np.array_equal(b @ b.T, c @ c):
        raise AssertionError("incidence identity")
    plus = (c + eye / PHI) / sqrt(5)
    minus = eye - plus
    fib = [0, 1]
    for _ in range(51):
        fib.append(fib[-1] + fib[-2])
    samples = []
    power_error = 0.0
    for n in range(25):
        signed = (
            np.exp(n * log(PHI)) * plus + np.exp(-n * log(PHI) + 1j * n * pi) * minus
        )
        actual = np.linalg.matrix_power(c, n)
        power_error = max(
            power_error, float(np.abs(actual - signed).max() / max(1, actual.max()))
        )
        gram = np.linalg.matrix_power(b @ b.T, n)
        direct = np.linalg.matrix_power(b, n)
        wp = int(np.linalg.matrix_power(path, n).sum())
        wc = int(np.linalg.matrix_power(cycle, n).sum())
        if (
            wp != 2 * fib[n + 3]
            or wc != 4 * 2**n
            or direct.tolist() != [[1, n], [0, 1]]
        ):
            raise AssertionError("walk identity")
        if n and gram.tolist() != [
            [fib[2 * n + 1], fib[2 * n]],
            [fib[2 * n], fib[2 * n - 1]],
        ]:
            raise AssertionError("alternating growth")
        if n in (0, 1, 2, 3, 4, 5, 6, 8, 10, 24):
            samples.append(
                {"length": n, "path": wp, "cycle": wc, "alternating": gram.tolist()}
            )
    return {
        "check_through": 24,
        "path_eigenvalues": a.round(10).tolist(),
        "cycle_eigenvalues": d.round(10).tolist(),
        "relative_power_error": round(power_error, 16),
        "walks": samples,
        "composition": {
            "arithmetic": (c @ c).tolist(),
            "existential": ((c @ c) > 0).tolist(),
            "repeat": (c * c).tolist(),
        },
    }


def run():
    out = {
        "spectrum": spectrum(),
        "pilot": audit(pilot),
        "journal": audit(journal),
        "extended": audit(extended),
    }
    # Convert tuples and counters to the exact shape used by a JSON readback.
    return json.loads(json.dumps(out, allow_nan=False))
