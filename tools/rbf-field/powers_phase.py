"""Retrospective transforms of complete grammar cubes, never an inference rule.

Signs denote the alphabetically earlier actor. The ordered square uses
(voice, position) = (++,+-,--,-+). The second traversal holds mention order
fixed across role reversal instead. Fourier indices label this chosen walk,
whereas the three underlying switches have order two. Margins are uncalibrated.
"""

from itertools import permutations

import numpy as np

SIGNALS = ("q56", "pair", "matched", "returned")
GRAY = ((1, 1), (1, -1), (-1, -1), (-1, 1))
WALK = np.array(list(permutations(range(4))))
V, P = np.array(GRAY).T
H = np.stack([np.ones(4), V, P, V * P])
ZETA = (1 + 1j) / np.sqrt(2)


def cubes(records):
    """Sort by group and align the two role halves by actor position."""
    cells = {}
    for row in records:
        g = row["group"]
        if not isinstance(g, str) or not g:
            raise ValueError("empty or invalid group")
        key = (row["role"], row["voice"], row["position"])
        if any(isinstance(k, bool) or k not in (1, -1) for k in key):
            raise ValueError("expected signed factors")
        block = cells.setdefault(g, {})
        if key in block:
            raise ValueError("duplicate cell")
        block[key] = [float(row["signals"][s]) for s in SIGNALS]
    if len(cells) != 64 or any(len(b) != 8 for b in cells.values()):
        raise ValueError("expected 64 complete cubes")
    x = np.array(
        [[[cells[g][y, v, p] for v, p in GRAY] for y in (1, -1)] for g in sorted(cells)]
    )
    if not np.isfinite(x).all():
        raise ValueError("nonfinite margin")
    return x


def parts(x, total):
    return (x / total).tolist() if total else None


def verify(a, b):
    error = float(np.max(np.abs(a - b), initial=0.0))
    if not np.allclose(a, b, atol=1e-10, rtol=1e-10):
        raise ArithmeticError(f"phase identity error {error}")
    return error


def spectrum(x, axis):
    # x dimensions are group, role, square index. Each Fourier transform
    # divides by the length of its input. Energy shares pool before division.
    f = np.fft.fft(x, norm="forward")
    # Difference opposite corners before combining them. This keeps a
    # constant or alternating square exactly at zero first harmonic.
    x0, x1, x2, x3 = np.moveaxis(x, -1, 0)
    s, d, t, e = x0 + x2, x0 - x2, x1 + x3, x1 - x3
    w = np.stack([s + t, d + e, d - e, s - t], axis=-1) / 4
    m, v, p, interaction = np.moveaxis(w, -1, 0)
    z = v + 1j * p
    # log[(exp x0 / exp x1)/(exp x3 / exp x2)] without exponentiation.
    log_ratio = (x[..., 0] - x[..., 1]) - (x[..., 3] - x[..., 2])
    valid = np.abs(z) > 0
    u = f[..., 1][valid]
    a, b = v[valid] / abs(z[valid]), p[valid] / abs(z[valid])
    circle = (a * a - b * b + 2j * a * b) / (a * a + b * b)
    raw = x.reshape(len(x), 8)
    c = np.fft.fft(raw, norm="forward")
    even, odd = w.mean(1), (w[:, 0] - w[:, 1]) / 2
    coeff = np.concatenate([even, odd], axis=1)
    total = float(np.mean(x * x))
    walsh = np.mean(coeff**2, axis=0)
    fourier = np.mean(abs(c) ** 2, axis=0)
    # Permute the four forms identically in both halves. The odd sum
    # stays fixed although individual frequency pairs can move.
    reordered = x[:, :, WALK].transpose(0, 2, 1, 3).reshape(len(x), 24, 8)
    energies = np.mean(abs(np.fft.fft(reordered, norm="forward")) ** 2, axis=0)
    fundamental = energies[:, 1] + energies[:, 7]
    residuals = {
        "c4_mean": verify(f[..., 0], m),
        "c4_rotated_contrasts": verify(ZETA * np.sqrt(2) * f[..., 1], z),
        "c4_log_ratio": verify(4 * f[..., 2], log_ratio),
        "c4_interaction": verify(f[..., 2], interaction),
        "c4_circle": verify(1j * (u / abs(u)) ** 2, circle),
        "c4_inverse": verify(np.fft.ifft(f, norm="forward"), x),
        "c4_parseval": verify(2 * abs(f[..., 1]) ** 2, v * v + p * p),
        "c8_inverse": verify(np.fft.ifft(c, norm="forward"), raw),
        "c8_role_swap": verify(
            np.fft.fft(np.roll(raw, 4, axis=-1), norm="forward"),
            c * (-1) ** np.arange(8),
        ),
        "walsh_inverse": verify(np.stack([even + odd, even - odd], axis=1) @ H, x),
        "parseval": verify(np.sum(abs(c) ** 2, axis=1), np.mean(raw**2, axis=1)),
        "odd": verify(np.sum(abs(c[:, 1::2]) ** 2, axis=1), np.sum(odd**2, axis=1)),
        "odd_permutations": verify(energies[:, 1::2].sum(axis=1), walsh[4:].sum()),
    }
    labels = ["mean", "voice", axis, "voice_" + axis]
    labels += ["role", "role_voice", "role_" + axis, "role_voice_" + axis]
    return {
        "c4_undefined_circle": int((~valid).sum()),
        "c4_share": parts(np.mean(abs(f) ** 2, axis=(0, 1)), total),
        "c8_share": parts(fourier, total),
        "c8_odd_share": float(fourier[1::2].sum() / fourier.sum()) if total else None,
        "c8_first_pair_range": parts(
            np.array([fundamental.min(), fundamental.max()]), total
        ),
        "walsh_share": dict(zip(labels, parts(walsh, total), strict=True))
        if total
        else None,
        "max_abs_errors": residuals,
    }


def signal(x):
    # This label join is only for the post hoc audit. Independent fair flips
    # of whole blocks have zero expected signed mean with the exact SD below.
    oriented = x * np.array([1, -1])[None, :, None]
    block = oriented.mean((1, 2))
    rms = float(np.sqrt(np.mean(x * x)))
    flipped = x.copy()
    flipped[::2] *= -1
    # Reversing the actor while keeping the first-mentioned name fixed
    # toggles actor position, i.e. swaps square indices 0/1 and 2/3.
    mention = x.copy()
    mention[:, 1] = x[:, 1, [1, 0, 3, 2]]

    def power(t):
        return abs(np.fft.fft(t.reshape(len(t), 8), norm="forward")) ** 2

    return {
        "hits": int(np.sum(oriented > 0)),
        "ties": int(np.sum(oriented == 0)),
        "signed_mean": float(block.mean()),
        "truth_cosine": float(block.mean() / rms) if rms else None,
        "fair_flip_mean_sd": float(np.linalg.norm(block) / len(block)),
        "alternating_flip_hits": int(
            np.sum(flipped[:, 0] > 0) + np.sum(flipped[:, 1] < 0)
        ),
        "alternating_flip_power_error": verify(power(x), power(flipped)),
        "position": spectrum(x, "position"),
        "mention": spectrum(mention, "mention"),
    }


def report(records):
    x = cubes(records)
    return {name: signal(x[..., i]) for i, name in enumerate(SIGNALS)}
