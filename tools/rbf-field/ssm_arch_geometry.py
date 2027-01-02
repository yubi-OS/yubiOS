"""Finite Archimedes and Basel controls for SSM. No observed vectors or labels."""

from fractions import Fraction
from itertools import product
from math import floor, pi, sqrt

import numpy as np
from ssm_phase_geometry import PHI, lens


def _err(actual, target):
    return float(np.max(np.abs(np.asarray(actual) - target)))


def broken_chords():
    """Project the midpoint of the arc through B onto BC in the Euclidean plane."""
    # B = 1. A lies i steps clockwise and C lies j steps counterclockwise.
    # i < j and i+j < N imply AB < BC even when BC spans the longer arc.
    n = 64
    i, j = np.triu_indices(n, 1)
    keep = (i > 0) & (i + j < n)
    left, right = i[keep] * (2 * pi / n), j[keep] * (2 * pi / n)
    a, c = np.exp(-1j * left), np.exp(1j * right)
    m = np.exp(0.5j * (right - left))
    along = ((m - 1) / (c - 1)).real
    if not np.all((along > 0) & (along < 0.5)):
        raise ArithmeticError("foot outside first half of longer chord")
    f = 1 + along * (c - 1)
    ab, bc, bf, fc = abs(a - 1), abs(c - 1), abs(f - 1), abs(c - f)
    # Q59's signed preference with the query at B and candidates A and C.
    margin = a.real - c.real
    return {
        "triples": len(f),
        "major_BC_arcs": int((right > pi).sum()),
        "errors": {
            "perpendicular": _err(((m - f) * (c - 1).conj()).real, 0),
            "sum": _err(fc, (bc + ab) / 2),
            "difference": _err(bf, (bc - ab) / 2),
            "balance": _err(ab + bf, fc),
            "margin": _err(margin, 2 * bf * fc),
            "log_ratio": _err((bc - ab) / (bc + ab), np.tanh(np.log(bc / ab) / 2)),
        },
    }


def _circle(a, b):
    if np.any((a == 0) & (b == 0)):
        raise ValueError("direction undefined at zero")
    return (a + 1j * b) ** 2 / (a * a + b * b)


def signed_pairs():
    a, b = np.array([p for p in product(range(-16, 17), repeat=2) if any(p)]).T
    p, q = (a + b) / 2, (a - b) / 2
    z = _circle(a, b)
    golden = _circle(PHI, 1)
    fib = [0, 1]
    for _ in range(65):
        fib.append(sum(fib[-2:]))
    for n in range(2, 65):
        x, y = fib[n + 1], fib[n]
        # v=(x,y), Cv-v=(y,x-y). Evaluate the quadratic in integer arithmetic.
        if (x + y, x - y) != (fib[n + 2], fib[n - 1]):
            raise ArithmeticError("Fibonacci chord")
        quad = x * x - x * y - y * y
        if quad != (-1) ** n or y * y - y * (x - y) - (x - y) ** 2 != -quad:
            raise ArithmeticError("Fibonacci displacement")
    return {
        "signed_pairs": len(a),
        "fibonacci_first_last_n": [2, 64],
        "fibonacci_normalized_abs_quadratic": {
            str(n): 1 / (fib[n + 1] ** 2 + fib[n] ** 2) for n in (2, 8, 16, 32, 64)
        },
        "errors": {
            "walsh_exchange": _err(_circle(p, q), 1j * z.conj()),
            "inverse_a": _err(p + q, a),
            "inverse_b": _err(p - q, b),
            "sign_collision": _err(_circle(-a, -b), z),
            "golden_null": _err(golden, (1 + 2j) / sqrt(5)),
            "fibonacci_ratio_n64": _err(fib[66] / fib[63], PHI**3),
        },
    }


def pentagon():
    # On a unit circle the SSM axial lens acts by a fractional linear map.
    points = np.exp(2j * pi * np.arange(5) / 5)
    xy = np.column_stack((points.real, points.imag))
    errors = {}
    ratios = {}
    for scale in (0.25, 1, 4):
        lifted = lens(xy, np.array([1, 0]), scale)
        z = lifted[:, 0] + 1j * lifted[:, 1]
        t = (1 - scale) / (1 + scale)
        a, b, c, d = [np.roll(z, -j) for j in range(4)]
        cr = (a - c) * (b - d) / ((a - d) * (b - c))
        ratio = abs(a - c) / abs(a - b)
        ratios[str(scale)] = [float(ratio.min()), float(ratio.max())]
        errors[f"cross_ratio_{scale}"] = _err(cr, PHI)
        errors[f"mobius_{scale}"] = _err(z, (points + t) / (t * points + 1))
        if scale == 1:
            errors["golden_chord"] = _err((ratio + 1) / (ratio - 1), PHI**3)
    return {"diagonal_to_side_range": ratios, "errors": errors}


def _lift(r, theta):
    r, theta = np.broadcast_arrays(r, theta)
    s = 2 * r / (1 + r**2)
    # Computing (1-r²)/(1+r²) directly loses its +1 too early at r=2**27.
    z = np.where(r > 1, 2 / (1 + r**2) - 1, 1 - 2 * r**2 / (1 + r**2))
    return np.stack([s * np.cos(theta), s * np.sin(theta), z], axis=-1)


def recover_radius(x):
    """Use all three stored coordinates. Report a rounded south pole as missing."""
    x = np.asarray(x, dtype=float)
    if x.shape[-1:] != (3,) or not np.isfinite(x).all():
        raise ValueError("expected finite three-coordinate lift")
    u, v, z = np.moveaxis(x, -1, 0)
    radial = np.hypot(u, v)
    # Avoid cancellation from 1+z near the excluded pole.
    upper = z >= 0
    denom = np.where(upper, 1 + z, radial)
    return np.divide(
        np.where(upper, radial, 1 - z),
        denom,
        out=np.full_like(denom, np.nan),
        where=denom > 0,
    )


def storage():
    # Compute in float64, cast the lift to storage precision, decode in float64.
    r = np.exp2(np.arange(31, dtype=float))
    out = {}
    for dtype in (np.float16, np.float32, np.float64):
        x = _lift(r, 0).astype(dtype).astype(float)
        z = x[:, 2]
        one = np.divide(1 - z, 1 + z, out=np.full_like(z, np.nan), where=z > -1) ** 0.5
        triple = recover_radius(x)
        records = {}
        for key, y in (("height", one), ("all", triple)):
            lost = np.flatnonzero(~np.isfinite(y))
            records[key] = {
                "first_missing_power_of_two": int(lost[0]) if len(lost) else None,
                "missing": len(lost),
                "worst_finite_relative_error": float(np.nanmax(abs(y / r - 1))),
            }
        out[dtype.__name__] = records
    naive = (1 - r**2) / (1 + r**2)
    return {
        "exponents": [0, 30],
        "stored": out,
        "direct_quotient_float64_first_pole_exponent": int(
            np.flatnonzero(naive == -1)[0]
        ),
    }


def spirals():
    # Include every eighth-turn sample of (1+i)^n up to two complete turns.
    quarter = np.arange(257) / 32
    theta = quarter * (pi / 2)
    r = np.array([1 + quarter, PHI**quarter, 2**quarter])
    phase = np.exp(1j * theta)
    z = r * phase
    turns = z[:, 128:] - z[:, :-128]
    lift = _lift(r, theta)
    errors = {
        "power_samples": _err(z[2, ::16] / (1 + 1j) ** np.arange(17), 1),
        "unit_phase": _err(z / abs(z), phase),
        "squared_antipodes": _err((-z / abs(z)) ** 2, phase**2),
        "linear_turn": _err(turns[0], 4 * phase[:-128]),
        "golden_turn": _err(turns[1] / z[1, :-128], 3 * PHI + 1),
        "binary_turn": _err(turns[2] / z[2, :-128], 15),
    }
    for s in (0.25, 1, 4):
        moved = lens(lift, np.array([0, 0, 1]), s)
        errors[f"lens_{s}"] = _err(moved, _lift(s * r, theta))
        errors[f"radius_{s}"] = _err(recover_radius(moved) / (s * r), 1)
    # All unordered pairs include equal-phase/different-radius observations.
    i, j = np.triu_indices(z.size, k=1)
    x, y = z.flat[i], z.flat[j]
    radial = (abs(x) - abs(y)) ** 2
    angular = abs(x) * abs(y) * abs(x / abs(x) - y / abs(y)) ** 2
    d2 = abs(x - y) ** 2
    errors["distance_scaled"] = _err((d2 - radial - angular) / (1 + d2), 0)
    for gamma in (1 / 64, 1, 64):
        errors[f"rbf_{gamma}"] = _err(
            np.exp(-gamma * d2), np.exp(-gamma * radial) * np.exp(-gamma * angular)
        )
    return {
        "phase_samples_per_family": len(theta),
        "pairs": len(i),
        "end_radii": r[:, -1].tolist(),
        "errors": errors,
    }


def reversal():
    # A fixed affine reader. The same affine threshold is used at both endpoints.
    theta = np.linspace(0, pi, 65)
    threshold = 0.4
    angular = abs(theta - np.arccos(threshold))
    centered = abs(np.cos(theta) - threshold)
    x = np.column_stack((np.cos(theta), np.sin(theta)))
    tie = np.array([threshold, sqrt(1 - threshold**2)])
    ratios = np.array([1.25, 1.5, PHI, 2, 3])
    critical = 1 / (ratios - 1)
    step = 1 - 1 / ratios
    opposing = -critical[:, None] * np.array([0.99, 1, 1.01])
    new = (1 - step[:, None]) + step[:, None] * opposing
    if not (np.all(new[:, 0] > 0) and np.all(new[:, 2] < 0)):
        raise ArithmeticError("reversal on wrong side of tie")
    return {
        "ratios": ratios.tolist(),
        "critical_opposing_to_current": critical.tolist(),
        "errors": {
            "sphere_chord": _err(
                np.linalg.norm(x - tie, axis=1), 2 * np.sin(angular / 2)
            ),
            "euclidean_tie": _err(centered, abs(x[:, 0] - tie[0])),
            "update_tie": _err(new[:, 1], 0),
            "golden_step": _err(step[2], PHI**-2),
            "golden_threshold": _err(critical[2], PHI),
        },
    }


def basel():
    # Midpoints avoid jumps. A uniform grid longer than twice the truncation
    # integrates the squared Fourier polynomial exactly in real arithmetic.
    n = np.arange(1, 257, dtype=float)
    c = 2 * (-1) ** (n + 1) / (pi * n)
    theta = (np.arange(1024) + 0.5) * (2 * pi / 1024) - pi
    saw = np.sin(theta[:, None] * n) @ c
    tail = pi**2 / 6 - np.sum(n**-2)
    if not 1 / 257 < tail < 1 / 256:
        raise ArithmeticError("Basel tail")
    # Rod length 2, diffusivity 1/4. The initial profile x is meant in L².
    length = 2.0
    x = length * np.arange(513) / 512
    w = pi * n / length
    basis = np.sin(x[:, None] * w)
    times = np.array([0, 0.01, 0.1, 1])
    amplitude = length * c * np.exp(-0.25 * times[:, None] * w**2)
    u = amplitude @ basis.T
    energy = length / 2 * np.sum(amplitude**2, axis=1)
    # Integrate the original linear profile independently for the low modes.
    nodes, weights = np.polynomial.legendre.leggauss(64)
    position = length * (nodes + 1) / 2
    initial = (weights * position) @ np.sin(position[:, None] * w[:16])
    # Enumerate independent symmetric signs, then allocate a common sign to
    # one quarter of every variance, keeping the eight marginal variances.
    signs = np.array(list(product([-1, 1], repeat=9)))
    independent = signs[:, 1:] / n[:8]
    shared = (sqrt(0.75) * signs[:, 1:] + 0.5 * signs[:, :1]) / n[:8]
    diagonal = np.sum(n[:8] ** -2)
    variance = float(np.var(shared.sum(1)))
    return {
        "modes": len(n),
        "tail": float(tail),
        "truncated_saw_mean_square": float(np.mean(saw**2)),
        "rod_times": times.tolist(),
        "rod_energy": energy.tolist(),
        "independent_variance": float(diagonal),
        "correlated_variance": variance,
        "errors": {
            "saw_parseval": _err(np.mean(saw**2), 0.5 * (c @ c)),
            "saw_restored_power": _err(np.mean(saw**2) + 2 * tail / pi**2, 1 / 3),
            "rod_initial_coefficients": _err(initial, amplitude[0, :16]),
            "rod_parseval": _err(
                length / 512 * np.sum(u[:, 1:-1] ** 2, axis=1), energy
            ),
            "rod_restored_energy": _err(
                energy[0] + 2 * length**3 * tail / pi**2, length**3 / 3
            ),
            "rod_boundaries": _err(u[:, [0, -1]], 0),
            "independent": _err(np.var(independent.sum(1)), diagonal),
            "marginals": _err(np.var(shared, axis=0), n[:8] ** -2),
            "covariance": _err(
                variance, 0.75 * diagonal + 0.25 * np.sum(1 / n[:8]) ** 2
            ),
        },
    }


def _atan_bounds(k):
    # Even partial sum underestimates arctan(1/k). Bound by the next term.
    low = sum(Fraction((-1) ** n, (2 * n + 1) * k ** (2 * n + 1)) for n in range(170))
    return low, low + Fraction(1, 341 * k**341)


def digits():
    """Certify the two floors by exact rational Machin bounds."""
    a, b = _atan_bounds(5)
    c, d = _atan_bounds(239)
    scale = 10**230
    bounds = (floor(scale * (16 * a - 4 * d)), floor(scale * (16 * b - 4 * c)) + 1)
    out = {}
    for name, power, multiplier, divisor in (
        ("basel", 2, 10**215, 6),
        ("pi_power", 434, 1, 1),
    ):
        low, high = (x**power * multiplier // (scale**power * divisor) for x in bounds)
        if high != low or len(str(low)) != 216:
            raise ArithmeticError("integer floor not certified")
        out[name] = str(low)
    return out


def run():
    values = {
        "chords": broken_chords(),
        "signed": signed_pairs(),
        "pentagon": pentagon(),
        "spirals": spirals(),
        "reversal": reversal(),
        "basel": basel(),
    }
    for name, value in values.items():
        if not all(0 <= err < 1e-11 for err in value["errors"].values()):
            raise ArithmeticError(name)
    return {**values, "storage": storage(), "digits": digits()}
