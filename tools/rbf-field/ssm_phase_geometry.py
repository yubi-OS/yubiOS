"""G1–4 diagnostic on one query panel. Independent of the deployed selector.

All comparators use the same 60 references for each predicate and assign one
unit of occupancy to the event with the largest key score. Ties use the first
index. Direction is decided by normalized key mass *within* the winning event.
Only scoring uses query labels. Query order is event, direction, voice, position.
"""

from itertools import pairwise, product

import numpy as np

PHI = (1 + 5**0.5) / 2
KEY = np.array([0, 0, 1, 1] + ([0] * 4 + [1] * 4) * 2)
BITS = np.array(list(product((0, 1), repeat=3)))
H = (-1.0) ** (BITS @ BITS.T)


def soft(z):
    u = np.exp(z - z.max(-1, keepdims=True))
    return u / u.sum(-1, keepdims=True)


def dot(x, y):
    return (x * y).sum(-1, keepdims=True)


def lens(x, p, a):
    """Spherical dilation from pole p using the reference RMS chart radius."""
    c = dot(x, p)
    return ((1 + c - a * a * (1 - c)) * p + 2 * a * (x - c * p)) / (
        1 + c + a * a * (1 - c)
    )


def median_chord(r):
    k = r @ r.swapaxes(-1, -2)
    i, j = np.triu_indices(k.shape[-1], 1)
    return np.median(2 - 2 * k[:, i, j], axis=-1)[:, None, None]


def walsh(scores):
    """Only the 2 x 8 factorial scores per event are changed, never neutral keys."""
    a = scores.reshape(*scores.shape[:2], 3, 20)
    banks = a[..., 4:].reshape(*a.shape[:-1], 2, 8)
    c = banks @ H / 8

    def rebuild(coeff):
        z = a.copy()
        z[..., 4:] = (coeff @ H).reshape(*a.shape[:-1], 16)
        return z.reshape(scores.shape)

    phase = np.abs(c)
    phase[..., 0] = c[..., 0]
    flip = c.copy()
    flip[..., 4:] *= -1
    power = (c * c).sum(axis=(0, 1, 2, 3))
    signed = rebuild(c)
    return {
        "signed": signed,
        "amplitude": rebuild(phase),
        "role_halfturn": rebuild(flip),
    }, {
        "order": ["dc", "P", "V", "VP", "Y", "YP", "YV", "YVP"],
        "centered_energy_share": (power[1:] / max(power[1:].sum(), 1e-30)).tolist(),
        "signed_max_error": float(abs(signed - scores).max()),
        "parseval_max_error": float(
            abs((c * c).sum(-1) - (banks * banks).mean(-1)).max()
        ),
        "euler_max_error": float(abs(np.exp(1j * np.pi * (BITS @ BITS.T)) - H).max()),
    }


def margins(b, rng, trades=None):
    """Fixed-prefix Curveball control preserving every row and column sum."""
    x = b.copy()
    for i, j in rng.integers(
        len(x), size=(10 * len(x) if trades is None else trades, 2)
    ):
        idx = np.flatnonzero(x[i] != x[j])
        if len(idx) > 1:
            x[i, idx] = rng.permutation(x[i, idx])
            x[j, idx] = ~x[i, idx]
    return x


def entropy_null(b, seed):
    """128 correlated entropy draws at the observed depth, no mixing claim."""
    rng = np.random.default_rng(seed)

    def entropy(x):
        counts = np.unique(np.packbits(x, axis=1), axis=0, return_counts=True)[1]
        p = counts / len(x)
        return float(-p @ np.log2(p))

    observed = entropy(b)
    values = []
    for _ in range(4):
        x = margins(b, rng)
        for _ in range(32):
            x = margins(x, rng, len(x))
            values.append(entropy(x))
    sd = float(np.std(values, ddof=1))
    z = float((observed - np.mean(values)) / sd) if sd > 1e-12 else None
    return {
        "observed_bits": observed,
        "draws": len(values),
        "mean_bits": float(np.mean(values)),
        "sd_bits": sd,
        "z": z,
        "level_dbc": float(20 * np.log10(abs(z))) if z else None,
        "lower_tail": (1 + sum(v <= observed + 1e-12 for v in values))
        / (1 + len(values)),
    }


def fourier(x, q):
    """PC1 address on a half circle. Fit the chart plane from references only."""
    lo = np.min(x[:, 0])
    delta = np.ptp(x[:, 0])
    if delta <= 1e-12:
        raise ValueError("empty curve interval")

    def design(z):
        t = np.pi * np.clip((z[:, 0] - lo) / delta, 0, 1)
        turn = t[:, None] * np.arange(1, 4)
        return np.column_stack((np.ones(len(t)), np.cos(turn), np.sin(turn)))

    f = design(x)
    ridge = np.diag([0.0] + [0.001] * 6)
    coef = np.linalg.solve(f.T @ f + ridge, f.T @ x)
    return design(q) @ coef


def edit(bits, mean, sd, axes):
    """Minimize distance to the chart-origin pole, identity before single toggles."""
    options = np.logical_xor(
        bits[:, None, :], np.eye(bits.shape[1] + 1, dtype=bool)[:, 1:]
    )
    plane = ((options - mean) / sd) @ axes
    sq = dot(plane, plane).squeeze(-1)
    chord = 2 * np.sqrt(sq / (1 + sq))
    chosen = chord.argmin(1)
    return options[np.arange(len(bits)), chosen], chord[:, 0] - chord.min(1)


def chart(r, q, rng, block=0):
    """Reference-only PCA with median bits, z-scored binary PCA plane and RMS lift."""
    mu = r.mean(0)
    x = r - mu
    val, u = np.linalg.eigh(x @ x.T)
    pos = np.flatnonzero(val > max(1e-12, val[-1] * 1e-12))[::-1]
    if len(pos) == 0:
        raise ValueError("empty reference PCA")
    axes = x.T @ u[:, pos] / np.sqrt(val[pos])
    s = x @ axes
    theta = np.median(s, axis=0)
    b = s > theta
    sizes = [1]
    for i in range(1, b.shape[1] + 1):
        n = len(np.unique(b[:, :i], axis=0))
        if n * n < 2 * sizes[-1] ** 2:
            break
        sizes.append(n)
    d = len(sizes) - 1
    if not d:
        raise ValueError("no half-bit prefix")
    b = b[:, :d]
    qb = (q - mu) @ axes[:, :d] > theta[:d]

    def sim(targets):
        return 1 - (qb[:, None] != targets).mean(-1)

    z = (b - b.mean(0)) / b.std(0)
    zq = (qb - b.mean(0)) / b.std(0)
    _, ev, vh = np.linalg.svd(z, full_matrices=False)
    a = vh[:2].T / np.sqrt((ev[:2] ** 2).sum() / len(r))

    def lift(v):
        k = dot(v, v)
        return np.column_stack((2 * v, 1 - k)) / (1 + k)

    refs = lift(z @ a)
    sphere = lift(zq @ a) @ refs.T
    bit_v2 = float((ev[:2] ** 2).sum() / (ev**2).sum())
    native_v2 = float(val[pos[:2]].sum() / val[pos].sum())
    # These arms change the query alone and retain all original reference keys.
    curve = lift(fourier(z @ a, zq @ a)) @ refs.T if bit_v2 >= 0.4 else q @ r.T
    edited, gain = edit(qb, b.mean(0), b.std(0), a)
    edited_score = lift(((edited - b.mean(0)) / b.std(0)) @ a) @ refs.T
    shuffled = margins(b, rng)
    return {
        "half_bit": sim(b),
        "curveball": sim(shuffled),
        "bit_sphere": sphere,
        "gated_fourier": curve,
        "pole_edit": edited_score,
    }, {
        "depth": d,
        "classes": sizes[-1],
        "native_v2": native_v2,
        "bit_v2": bit_v2,
        "native_gate": native_v2 >= 0.4,
        "bit_gate": bit_v2 >= 0.4,
        "margin_flips": int((b != shuffled).sum()),
        "null": entropy_null(b, 52409 + block),
        "pole_edits": int((gain > 0).sum()),
        "mean_chord_gain": float(gain.mean()),
    }


def steps(ratio):
    if not np.isfinite(ratio) or ratio <= 1:
        raise ValueError("precision ratio must exceed one")
    grid = [4.0]
    while grid[-1] * ratio < 64 - 1e-10:
        grid.append(grid[-1] * ratio)
    return np.array([*grid, 64.0])


def feedback(grid, score, gram, fixed=False):
    """Q43 mean-fixed integration entirely in key coordinates.

    Retain squared trajectory norm and dot with launch for angular change.
    No renormalization. The last score is read at precision 64 outside the loop.
    """
    k = score
    norm = proj = np.ones(k.shape[:2])
    gain = []
    for s, t in pairwise(grid):
        h = 1 - s / t
        w = soft((64 if fixed else s) * k)
        m = w @ gram
        norm = (
            (1 - h) ** 2 * norm
            + 2 * h * (1 - h) * (w * k).sum(-1)
            + h * h * (w * m).sum(-1)
        )
        proj = (1 - h) * proj + h * (w * score).sum(-1)
        k = (1 - h) * k + h * m
        gain.append(float((w * w).sum(-1).mean()))
    angle = np.arccos(np.clip(proj / np.sqrt(np.maximum(norm, 1e-30)), -1, 1))
    return k, angle, gain


def local_growth(score, gram, precision):
    """Instantaneous Q43 rates, all keys at the initial query before feedback."""
    w = soft(precision * score)
    wm = w @ gram
    centered = gram[:, None] - wm[..., None] - wm[..., None, :] + dot(w, wm)[..., None]
    v = np.sqrt(w)
    cov = v[..., None] * centered * v[..., None, :]
    g = precision * np.linalg.eigvalsh(cov)[..., -1] - 1
    return {
        "mean_rate": float(g.mean()),
        "positive": int((g > 0).sum()),
        "total_mass_error": float(abs(w.sum() - g.size)),
        "max_mass_error": float(abs(w.sum(-1) - 1).max()),
    }


def recognize(score, precision=64, labels=KEY):
    x = score.reshape(*score.shape[:2], 3, 20)
    events = x.max(-1)
    e = events.argmax(-1)
    selected = np.take_along_axis(x, e[..., None, None], axis=2).squeeze(2)
    w = soft(precision * selected)
    p = (
        w
        * np.broadcast_to(labels, x.shape)[
            np.arange(len(x))[:, None], np.arange(x.shape[1]), e
        ]
    ).sum(-1)
    return (
        e,
        p,
        {
            "event_ties": int(
                ((events == events.max(-1, keepdims=True)).sum(-1) > 1).sum()
            ),
            "direction_ties": int((abs(p - 0.5) <= 1e-12).sum()),
            "key_collision": float((w * w).sum(-1).mean()),
            "direction_collision": float((p * p + (1 - p) ** 2).mean()),
            "mass_error": float(abs(w.sum(-1) - 1).max()),
            "total_mass_error": float(abs(w.sum() - p.size)),
        },
    )


def run(ref, q):
    ref, q = np.asarray(ref, float), np.asarray(q, float)
    if (
        ref.ndim != 4
        or ref.shape[1:3] != (3, 20)
        or not len(ref)
        or q.shape != (len(ref), 3, 2, 4, ref.shape[-1])
        or not all(
            np.allclose(np.linalg.norm(x, axis=-1), 1, rtol=0, atol=1e-7)
            for x in (ref, q)
        )
    ):
        raise ValueError("need aligned unit reference and query panels")
    r = ref.reshape(len(ref), 60, -1)
    y = q.reshape(len(q), 24, -1)
    rng = np.random.default_rng(52409)
    rt = r.swapaxes(-1, -2)
    native = y @ rt
    target = np.arange(24) // 8
    truth = np.arange(24) // 4 % 2
    e0, p0, _ = recognize(native)

    def decision(p):
        return p > 0.5 + 1e-12

    d0 = decision(p0)
    good = (e0 == target) & (d0 == truth)
    arms = {}

    def evaluate(name, k, angle=None, precision=64, labels=KEY):
        e, p, out = recognize(k, precision, labels)
        pred = decision(p)
        event = e == target
        right = pred == truth
        joint = event & right
        same = e == e0
        out.update(
            event=int(event.sum()),
            direction_index=int(right.sum()),
            joint=int(joint.sum()),
            joint_by_block=joint.sum(1).tolist(),
            event_changed=int((~same).sum()),
            agreed_both=int((same & (pred == d0)).sum()),
            same_event_flipped=int((same & (pred != d0)).sum()),
            gained=int((~good & joint).sum()),
            lost=int((good & ~joint).sum()),
            joint_in_both_directions=int(
                joint.reshape(len(k), 3, 2, 4).all(axis=2).sum()
            ),
            mean_abs_probability_shift=float(abs(p - p0).mean()),
            same_event_fisher_radians=float(
                (
                    2
                    * abs(
                        np.arcsin(np.sqrt(np.clip(p, 0, 1)))
                        - np.arcsin(np.sqrt(np.clip(p0, 0, 1)))
                    )
                )[same].mean()
            )
            if same.any()
            else None,
            mean_launch_radians=float(angle.mean()) if angle is not None else None,
        )
        arms[name] = out
        return out, e, p

    evaluate("native", native, np.zeros_like(p0))
    # Share a balanced permutation of signs per event across all its queries.
    shuffle = rng.permuted(np.broadcast_to(KEY, (len(r), 1, 3, 20)), axis=-1)
    evaluate("shuffle_sign", native, labels=shuffle)
    pole = r.mean(1, keepdims=True)
    length = np.linalg.norm(pole, axis=-1, keepdims=True)
    if (length < 1e-12).any():
        raise ValueError("degenerate pole")
    pole /= length
    c = dot(r, pole)
    if (
        not np.isfinite(c).all()
        or (abs(c + 1) < 1e-12).any()
        or (median_chord(r) <= 0).any()
    ):
        raise ValueError("degenerate pole or key distances")
    scale = np.mean((1 - c) / (1 + c), axis=1, keepdims=True) ** -0.5
    if not np.isfinite(scale).all():
        raise ValueError("degenerate reference scale")
    lenses = {}
    for name, a in (("rms", scale), ("reciprocal", 1 / scale)):
        yr, rr = lens(y, pole, a), lens(r, pole, a)
        k = yr @ rr.swapaxes(-1, -2)
        theta = np.arccos(np.clip(dot(y, yr), -1, 1))
        adj = median_chord(r) / median_chord(rr)
        evaluate(name, k, theta)
        evaluate(name + "_matched", k, theta, 64 * adj)
        lenses[name] = {
            "powers": a.ravel().tolist(),
            "precision_factor": adj.ravel().tolist(),
            "inverse_error": max(
                float(abs(lens(v, pole, 1 / a) - u).max())
                for u, v in ((y, yr), (r, rr))
            ),
            "unit_error": max(float(abs(dot(v, v) - 1).max()) for v in (yr, rr)),
        }
    charts, info = zip(
        *(chart(u, v, rng, i) for i, (u, v) in enumerate(zip(r, y, strict=True))),
        strict=True,
    )
    for method in charts[0]:
        k = np.stack([b[method] for b in charts])
        evaluate(method, k)
        if method == "bit_sphere":
            evaluate(
                "gated_sphere",
                np.where(
                    np.array([z["bit_gate"] for z in info])[:, None, None], k, native
                ),
            )
    spectra, energy = walsh(native)
    for name, k in spectra.items():
        evaluate(name, k)
    gram = r @ rt
    grids = {
        name: steps(ratio)
        for name, ratio in (("sqrt2", 2**0.5), ("phi", PHI), ("two", 2.0))
    }
    for n in (4, 6, 8):
        grids[f"log{n}"] = np.geomspace(4, 64, n + 1)
        grids[f"linear{n}"] = np.linspace(4, 64, n + 1)
    grids["log256"] = np.geomspace(4, 64, 257)
    trajectories = {}
    continuous, _, _ = feedback(grids["log256"], native, gram)
    ec, pc, _ = recognize(continuous)
    for name, g in grids.items():
        trajectories[name] = {"grid": g.tolist()}
        for fixed in (False, True):
            k, angle, collision = feedback(g, native, gram, fixed)
            code = name + ("_fixed" if fixed else "_vary")
            out, e, p = evaluate(code, k, angle)
            out["changed_vs_log256"] = int(
                ((e != ec) | (decision(p) != decision(pc))).sum()
            )
            out["max_key_delta_vs_log256"] = float(abs(k - continuous).max())
            out["mean_step_collision"] = float(np.mean(collision))
    return {
        "n": int(p0.size),
        "lenses": lenses,
        "charts": list(info),
        "walsh": energy,
        "arms": arms,
        "schedules": trajectories,
        "initial_growth": {str(s): local_growth(native, gram, s) for s in (4, 16, 64)},
    }
