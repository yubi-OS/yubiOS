"""Finite checks of the SSM phase identities, independent of reader scores."""

from itertools import product
from math import comb, pi, sqrt

import numpy as np

PHI = (1 + sqrt(5)) / 2


def _error(x, y):
    return float(np.max(np.abs(np.asarray(x) - y)))


def _roots():
    n = np.arange(2, 33)
    z = np.exp(1j * pi / n)
    sums = z + 1 / z
    radicals = {2: 0, 3: 1, 4: sqrt(2), 5: PHI, 6: sqrt(3), 8: sqrt(2 + sqrt(2))}
    fifth = z[3]
    x = sums[3]
    powers = np.arange(-16, 17)
    eighth = (1 + 1j) / sqrt(2)
    return {
        "reciprocal_sums_n2_to_32": sums.real.tolist(),
        "errors": {
            "minus_one": _error(z**n, -1),
            "cosines": _error(sums, 2 * np.cos(pi / n)),
            "radicals": float(max(abs(sums[i - 2] - v) for i, v in radicals.items())),
            "fifth_factor": _error(fifth**4 - fifth**3 + fifth**2 - fifth + 1, 0),
            "golden_polynomial": _error(x * x - x, 1),
            "reciprocal_phi": _error(2 * np.cos(2 * pi / 5), 1 / PHI),
            "eighth_turn": _error(eighth**powers, np.exp(1j * powers * pi / 4)),
            "powers_relative": _error(
                (1 + 1j) ** powers / sqrt(2) ** powers, np.exp(1j * powers * pi / 4)
            ),
        },
    }


def _quadratic():
    # Twice the quadratic matrix. Congruence checks all integer inputs at once.
    c = np.array([[1, 1], [1, 0]], dtype=object)
    g = np.array([[2, -1], [-1, -2]], dtype=object)
    r = np.array([[0, -1], [1, 0]], dtype=object)
    if not np.array_equal(r.T @ g @ r, -g):
        raise ArithmeticError("quarter turn")
    for n in range(65):
        m = np.linalg.matrix_power(c, n)
        if not np.array_equal(m.T @ g @ m, (-1) ** n * g):
            raise ArithmeticError("quadratic transport")
    # Each eigenspace is null for G. A signed invariant needs the cross term.
    plus = (c.astype(float) + np.eye(2) / PHI) / sqrt(5)
    minus = np.eye(2) - plus
    g = g.astype(float)
    theta = 2 * pi * np.arange(360) / 360
    z = np.exp(1j * theta)
    a, b = z.real, z.imag
    double = (a * a - b * b) + 2j * a * b
    q = a * a - a * b - b * b
    return {
        "integer_congruence_through": 64,
        "angles": len(theta),
        "errors": {
            "orthogonal_split": _error(plus @ minus, 0),
            "null_modes": max(_error(p @ g @ p, 0) for p in (plus, minus)),
            "cross_term": _error(plus @ g @ minus + minus @ g @ plus, g),
            "doubled_phase": _error(double, np.exp(2j * theta)),
            "quarter_turn": _error(np.roll(double, 90), -double),
            "raw_reversal": _error(np.roll(z, 180), -z),
            "folded_reversal": _error(np.roll(double, 180), double),
            "golden_angle": _error(q, sqrt(5) / 2 * np.cos(2 * theta + np.arctan(0.5))),
        },
    }


def _discrete():
    bits = np.array(list(product((0, 1), repeat=8)))
    inner = bits @ bits.T
    chi = (-1) ** inner
    # Q20 Walsh kernel expansion on all pairs of 8-bit words.
    degree = bits.sum(axis=1)
    distance = degree[:, None] + degree[None, :] - 2 * inner
    rho = np.exp(-0.75)
    weights = ((1 + rho) / 2) ** 8 * ((1 - rho) / (1 + rho)) ** degree
    # Q48's compatible bit pairs supply C as support, not as covariance.
    rows = np.array(
        [(*pair, z) for pair in ((0, 0), (0, 1), (1, 0)) for z in (1, 1, 0)]
    )
    support = np.zeros((2, 2))
    support[tuple(rows[:, :2].T)] = 1
    centered = rows - rows.mean(axis=0)
    # Q37 instead uses 4 symbols per coordinate, with 3 contrasts.
    grid = np.array(list(product(range(4), repeat=3)))
    hamming = (grid[:, None] != grid[None, :]).sum(axis=-1)
    spectrum = np.linalg.eigvalsh(np.exp(-0.75 * hamming))
    target = np.repeat(
        [(1 + 3 * rho) ** (3 - k) * (1 - rho) ** k for k in range(4)],
        [comb(3, k) * 3**k for k in range(4)],
    )
    return {
        "character_entries": int(chi.size),
        "four_symbol_grid": len(grid),
        "errors": {
            "walsh_phase": _error(np.exp(1j * pi * inner), chi),
            "walsh_square": _error(chi**2, 1),
            "walsh_kernel": _error((chi * weights) @ chi.T, rho**distance),
            "q48_support": _error(support, [[1, 1], [1, 0]]),
            "q48_variances": _error(
                np.linalg.eigvalsh(centered.T @ centered / 9), np.arange(1, 4) / 9
            ),
            "hamming_spectrum": _error(spectrum, np.sort(target)),
        },
    }


def _heat():
    # Q7 cycle heat trace from a finite Laplacian and Fourier spectrum.
    cycle_error = 0.0
    for n in range(3, 33):
        step = np.roll(np.eye(n), 1, axis=0)
        eigen = np.linalg.eigvalsh(2 * np.eye(n) - step - step.T)
        fourier = np.sort(4 * np.sin(pi * np.arange(n) / n) ** 2)
        for t in (0.125, 1, 2):
            cycle_error = max(
                cycle_error,
                _error(eigen, fourier),
                _error(np.exp(-t * eigen).sum(), np.exp(-t * fourier).sum()),
            )
    # Q12 surface measure is d(cos theta) d(phi). The square has degree 6.
    u, w = np.polynomial.legendre.leggauss(4)
    azimuth = 2 * pi * np.arange(16) / 16
    y = sqrt(70 / (64 * pi)) * (1 - u[:, None] ** 2) ** 1.5 * np.cos(3 * azimuth)
    norm = 2 * pi * (w @ (y * y).mean(axis=1))
    ell = np.arange(13)
    rates = ell * (ell + 1)
    t = np.arange(17)[:, None] / 17
    angle = 2 * pi * t * np.arange(1, 9)
    return {
        "cycle_sizes": [3, 32],
        "degree_three_eigenvalue": int(rates[3]),
        "errors": {
            "cycle_trace_and_modes": cycle_error,
            "harmonic_norm": _error(norm, 1),
            "heat_semigroup": _error(
                np.exp(-0.2 * rates) * np.exp(-0.1 * rates), np.exp(-0.3 * rates)
            ),
            "fourier_address": _error(
                np.exp(1j * angle), np.cos(angle) + 1j * np.sin(angle)
            ),
        },
    }


def _softmax(logits):
    z = np.exp(logits - logits.real.max(axis=-1, keepdims=True))
    return z / z.sum(axis=-1, keepdims=True)


def _evidence():
    # Subtract a common energy before exponentiation, keeping large margins finite.
    margins = np.array([-1e4, -8, -1, -0.25, 0, 0.25, 1, 8, 1e4])
    logits = np.column_stack((margins / 2, -margins / 2))
    p = _softmax(logits)
    signed = p @ np.exp(1j * np.array([0, pi]))
    alpha, beta = np.arcsin(np.sqrt([0.1, 0.65]))
    crossing = (pi / 4 - alpha) / (beta - alpha)
    # A normalized first moment may vanish even with positive evidence.
    angles = 2 * pi * np.arange(3) / 3
    roots = np.exp(1j * angles)
    logits3 = np.array([0.75, 0, -0.5])
    fields = np.exp(logits3 + 1j * angles)
    resultant = fields.sum() / np.abs(fields).sum()
    return {
        "binary_margins": margins.tolist(),
        "three_way_resultant": float(abs(roots.mean())),
        "q31_arc_crossing": float(crossing),
        "errors": {
            "ternary_amplitude": _error(np.abs(fields), np.exp(logits3)),
            "ternary_direction": _error(resultant, _softmax(logits3) @ roots),
            "signed_logistic": _error(
                signed, 2 * np.exp(-np.logaddexp(0, -margins)) - 1
            ),
            "signed_tanh": _error(signed, np.tanh(margins / 2)),
            "arc_threshold": _error(
                np.sin(alpha + crossing * (beta - alpha)) ** 2, 0.5
            ),
        },
    }


def _field():
    # Q1 latent addresses, Q10 inversion and Q43 softmax on unit references.
    t = np.arange(7) / 7
    refs = np.column_stack((np.cos(2 * pi * t), np.sin(2 * pi * t)))
    x = refs[1]
    h = 0.3
    p = _softmax(-((t - 0.4) ** 2) / (2 * h * h))
    radius = np.sum((refs - x) ** 2, axis=1)
    prior = np.log(np.arange(1, 8))
    jacobian_error = 0.0
    field_error = 0.0
    for s in PHI ** np.arange(-3, 5):
        k = np.exp(-s * radius / 2)
        prob = _softmax(prior + s * (refs @ x))
        field_error = max(
            field_error,
            _error(1 + np.log(k) / s, refs @ x),
            _error(prob, _softmax(prior + np.log(k))),
        )
        centered = refs - prob @ refs
        cov = (centered.T * prob) @ centered
        # Complex-step differentiation of the mean at fixed precision.
        probe = x + 1j * 1e-20 * np.eye(2)
        mean = _softmax(prior + s * (probe @ refs.T)) @ refs
        jacobian_error = max(jacobian_error, _error(mean.imag / 1e-20, s * cov))

    # Fixed-pole chart dilation is multiplicative. A planar rotation is isometric.
    def lens(z, u):
        y = np.exp(u) * z[1] / (1 + z[0])
        return np.array([1 - y * y, 2 * y]) / (1 + y * y)

    u, v = 0.25, -0.75
    q, k = complex(*x), complex(*refs[2])
    return {
        "errors": {
            "latent_gaussian": _error(p, _softmax((0.4 * t - t * t / 2) / h**2)),
            "field_inversion_and_weights": field_error,
            "mean_jacobian": jacobian_error,
            "lens_composition": _error(lens(lens(x, u), v), lens(x, u + v)),
            "relative_rotation": _error(
                (q * np.exp(1j * u)).conjugate() * k * np.exp(1j * v),
                q.conjugate() * k * np.exp(1j * (v - u)),
            ),
        }
    }


def run():
    checks = {
        "roots": _roots(),
        "quadratic": _quadratic(),
        "discrete": _discrete(),
        "heat": _heat(),
        "evidence": _evidence(),
        "field": _field(),
    }
    for name, section in checks.items():
        if not all(0 <= error < 1e-12 for error in section["errors"].values()):
            raise ArithmeticError(name)
    return checks
