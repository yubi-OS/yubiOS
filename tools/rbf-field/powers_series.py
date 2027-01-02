"""Finite checks on the real, complex and combined power sequences."""

import itertools
import json
import math
import sys
from pathlib import Path


def pair(z):
    return [z.real, z.imag]


def cycle(root, period):
    # Sample one entire period. A Cesaro mean averages PARTIAL SUMS.
    terms = [root**j for j in range(period)]
    prefixes = list(itertools.accumulate(terms))
    target = 1 / (1 - root)
    average = sum(prefixes) / period
    if abs(prefixes[-1]) > 1e-13 or abs(average - target) > 1e-13:
        raise ArithmeticError("cycle mean")
    abel = []
    for r in (0.5, 0.9, 0.99, 0.9999):
        # Independently regroup the absolutely convergent damped series by period.
        a = sum((r * root) ** n for n in range(period)) / (1 - r**period)
        if abs(a - 1 / (1 - r * root)) > 1e-10:
            raise ArithmeticError("damping")
        abel.append({"radius": r, "distance": abs(a - target)})
    return {
        "period": period,
        "cycle_sum": pair(prefixes[-1]),
        "mean_partial_sums": pair(average),
        "regularized": pair(target),
        "abel": abel,
        "max_partial_norm": max(map(abs, prefixes)),
    }


def report():
    r = math.sqrt(2)
    z = (1 + 1j) / r
    values = [cycle(1j, 4), cycle(z, 8), cycle(-z, 8)]
    worst = 0.0
    for n in range(65):
        # Exact powers of two on even steps avoid iterating an imprecise root.
        power = 2 ** (n // 2) * (r if n % 2 else 1.0)
        gaussian = (1 + 1j) ** n
        real = math.fsum(r**k for k in range(n + 1))
        normalized = real / r ** (n + 1)
        worst = max(
            worst,
            abs(r**n / power - 1),
            abs(gaussian / power - z**n),
            abs(z ** (2 * n) - (1j) ** n),
            abs((-z) ** (2 * n) - (1j) ** n),
            abs(normalized - (1 - r ** (-n - 1)) / (r - 1)),
        )
    bridge = abs(2 * values[1]["regularized"][1] - (1 + r))
    if max(worst, bridge) > 1e-12:
        raise ArithmeticError("power identity")
    return {
        "base": r,
        "through_n": 64,
        "normalized_at_64": normalized,
        "normalized_limit": 1 + r,
        "continued_function": 1 / (1 - r),
        "positive_pole_in_damping_radius": 1 / r,
        "cycles": dict(zip(("i", "principal", "negative"), values, strict=True)),
        "max_residual": worst,
        "bridge_residual": bridge,
    }


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(
        json.dumps(report(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
