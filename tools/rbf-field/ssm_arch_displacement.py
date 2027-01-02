"""Matched displacement controls for the 16-key transfer field.

The binary actor annotations only score decisions. No query is used to fit a
reference, and no path length combines unlike embedding and text spaces.
"""

from itertools import pairwise

import numpy as np
from scipy.stats import rankdata
from ssm_cross_route import Y
from ssm_phase_geometry import PHI, H, feedback, lens, soft, steps


def _norm(x):
    return np.linalg.norm(x, axis=-1)


def _unit(x):
    r = _norm(x)
    if (r < 1e-12).any() or not np.isfinite(r).all():
        raise ValueError("expected finite nonzero vectors")
    return x / r[..., None]


def _dot(x, y):
    return np.einsum("...i,...i->...", x, y)


def _keys(y, ref):
    return y @ ref.swapaxes(1, 2)


def _switch(start, end, roles):
    """The model resolves a tie toward actor zero."""
    a, b = (start < 0) == roles, (end < 0) == roles
    return {
        "correct": int(b.sum()),
        "rescued": int((~a & b).sum()),
        "lost": int((a & ~b).sum()),
        "ties": int((end == 0).sum()),
    }


def _auc(proximity, changed):
    """Probability that the positive has greater proximity, splitting ties."""
    n, k = changed.size, int(changed.sum())
    if k == 0 or k == n:
        return None
    ranks = rankdata(proximity.ravel())
    return float((ranks[changed.ravel()].sum() - k * (k + 1) / 2) / (k * (n - k)))


def _transfer(p, q, ref, moved, roles):
    """Keep the identities of the 16 keys even when their positions change."""
    diff = q - p
    tv = abs(diff).sum(-1) / 2
    old, new = p @ Y, q @ Y
    truth = (1 - 2 * roles)[..., None] * Y > 0
    # First redistribute at fixed coordinates, then move the references.
    fixed = diff @ ref
    change = q @ (moved - ref)
    delta = q @ moved - p @ ref
    diameter = np.sqrt(np.maximum(0, 2 - 2 * _keys(ref, ref).min(axis=(1, 2))))[:, None]
    size = _norm(fixed)
    if (size > tv * diameter + 1e-11).any() or _norm(
        delta - fixed - change
    ).max() > 1e-11:
        raise ArithmeticError("reference displacement identity")
    positive = tv > 1e-12
    return {
        **_switch(old, new, roles),
        "tv": float(tv.mean()),
        "gained_on_true_keys": float((np.maximum(diff, 0) * truth).sum(-1).mean()),
        "lost_on_true_keys": float((np.maximum(-diff, 0) * truth).sum(-1).mean()),
        "mass_error": float(abs(diff.sum(-1)).max()),
        "mean_shift": float(_norm(delta).mean()),
        "reweight": float(size.mean()),
        "reference_motion": float(_norm(change).mean()),
        "efficiency": float((size[positive] / (2 * tv[positive])).mean())
        if positive.any()
        else None,
    }


def _probabilities(raw, queries, ref, x, roles, returned):
    """Compare each arm to static normalized Gibbs, s=64, gamma=32."""
    k = _keys(x, ref)
    p = soft(64 * k)
    rx, rr = _norm(queries)[..., None], _norm(raw)[:, None]
    radial = (rx - rr) ** 2
    angular = rx * rr * (2 - 2 * k)
    total = rx**2 + rr**2 - 2 * _keys(queries, raw)
    if not np.allclose(radial + angular, total, rtol=1e-11, atol=1e-12):
        raise ArithmeticError("RBF split")
    out = {
        "unit_correct": int(((p @ Y < 0) == roles).sum()),
        "mean_radial_squared": float(radial.mean()),
        "mean_angular_squared": float(angular.mean()),
    }

    def add(name, weights, moved=ref):
        out[name] = _transfer(p, weights, ref, moved, roles)

    add("raw", soft(-32 * total), raw)
    add("radial_only", soft(-32 * radial))
    add("weighted_angular_only", soft(-32 * angular))
    pole = _unit(ref.mean(axis=1, keepdims=True))
    for name, factor in (("expand", 2**0.5), ("contract", 2**-0.5)):
        moved = lens(ref, pole, factor)
        add(name, soft(64 * _keys(lens(x, pole, factor), moved)), moved)

    # Two openings, each with a complete factor cube of actor, voice and position.
    c = k.reshape(*k.shape[:-1], 2, 8) @ H / 8
    add("walsh", soft(64 * (c @ H).reshape(k.shape)))
    c[..., 4:] *= -1
    add("role_half_turn", soft(64 * (c @ H).reshape(k.shape)))
    if returned is not None:
        add("receiver", soft(64 * _keys(returned, ref)))
    return out


def _margin_summary(x, end, axis, roles, offset=0.0):
    """Euclidean and spherical distances to an affine decision boundary."""
    d = _norm(axis)
    if (d < 1e-12).any() or (abs(offset) > d + 1e-12).any():
        raise ValueError("degenerate axis or unreachable boundary")
    start = _dot(x, axis) - offset
    last = _dot(end, axis) - offset
    tie = abs(start) / d
    angular = abs(
        np.arccos(np.clip((start + offset) / d, -1, 1))
        - np.arccos(np.clip(offset / d, -1, 1))
    )
    shift = end - x
    parallel = _dot(shift, axis) / d
    orthogonal = shift - (parallel / d)[..., None] * axis
    switched = (start < 0) != (last < 0)
    correct = (start < 0) == roles
    if (_norm(shift)[switched] + 1e-12 < tie[switched]).any():
        raise ArithmeticError("switched inside the Euclidean bound")
    # At a quarter budget in each registry, how many errors would a perfect
    # external check reach? Share exact tied ranks fractionally, without labels.
    budget = x.shape[1] // 4
    selected = np.zeros_like(tie)
    if budget:
        cutoff = np.partition(tie, budget - 1, axis=1)[:, budget - 1 : budget]
        near, equal = tie < cutoff, tie == cutoff
        selected = near + equal * ((budget - near.sum(1)) / equal.sum(1))[:, None]
    return {
        "checks": budget * len(x),
        "expected_errors_reached": float((selected * ~correct).sum()),
        "random_expected": float((~correct).sum() * budget / x.shape[1]),
        **_switch(start, last, roles),
        "initial_correct": int(correct.sum()),
        "mean_tie_distance": float(tie.mean()),
        "mean_tie_radians": float(angular.mean()),
        "auc_initial_error": _auc(-tie, ~correct),
        "auc_switch": _auc(-tie, switched),
        "auc_loss_among_correct": _auc(-tie[correct], switched[correct]),
        "auc_rescue_among_errors": _auc(-tie[~correct], switched[~correct]),
        "mean_parallel_abs": float(abs(parallel).mean()),
        "mean_perpendicular": float(_norm(orthogonal).mean()),
        "projection_error": float(abs(last - start - parallel * d).max()),
    }


def _grids():
    # F2,F3,... times four. Clip only the last interval at 64.
    golden = steps(PHI)
    fibonacci = np.array([4, 8, 12, 20, 32, 52, 64], float)
    return {
        "golden": golden,
        "fibonacci": fibonacci,
        "log6": np.geomspace(4, 64, 7),
        "linear6": np.linspace(4, 64, 7),
        "double": steps(2),
        "linear4": np.linspace(4, 64, 5),
    }


def _flip_test(a, b, c, ratio):
    """Check the update threshold in both orientations, omitting numerical ties."""
    ok = (abs(a) > 1e-12) & (abs(c) > 1e-12)
    predicted = -np.sign(a) * b > abs(a) / (ratio - 1)
    flip = (a < 0) != (c < 0)
    if (ok & (predicted != flip)).any():
        raise ArithmeticError("precision-ratio threshold")
    return int((ok & flip).sum()), int(ok.sum())


def _fisher(p):
    return 2 * np.arcsin(np.sqrt(np.clip(p[..., Y > 0].sum(-1), 0, 1)))


def _path(grid, x, ref, roles, axis, fixed=False):
    """Explicit vector integration. Cross-check independently in Gram coordinates."""
    y = x
    k = _keys(x, ref)
    begin = _dot(y, axis)
    speed0 = None
    path = rotation = tv = fisher = 0.0
    velocity = acceleration = 0.0
    checks = flips = lost = rescued = full_checks = full_flips = 0
    phi_start = _fisher(soft(4 * k))
    high = soft(64 * k) @ Y
    previous_p = soft(4 * k)
    for i, (s, t) in enumerate(pairwise(grid)):
        mean = soft((64 if fixed else s) * _keys(y, ref)) @ ref
        end = y + (1 - s / t) * (mean - y)
        a, b, c = (_dot(z, axis) for z in (y, mean, end))
        count, n = _flip_test(a, b, c, t / s)
        checks += n
        flips += count
        if abs(t / s - PHI) < 1e-12:
            full_checks += n
            full_flips += count
        switched = _switch(a, c, roles)
        lost += switched["lost"]
        rescued += switched["rescued"]
        path += _norm(end - y)
        rotation += np.arccos(np.clip(_dot(_unit(end), _unit(y)), -1, 1))
        speed = (end - y) / (t - s)
        velocity += float(_norm(speed).mean())
        if speed0 is not None:
            acceleration += float(
                _norm(2 * (speed - speed0) / (t - grid[i - 1])).mean()
            )
        speed0 = speed
        # Read all paths at the grid precision, even for frozen-field updates.
        p = soft(t * _keys(end, ref))
        tv += abs(p - previous_p).sum(-1) / 2
        fisher += abs(_fisher(p) - _fisher(previous_p))
        previous_p = p
        y = end
    gram_k, _, _ = feedback(grid, k, _keys(ref, ref), fixed)
    err = float(abs(gram_k - _keys(y, ref)).max())
    if err > 1e-11:
        raise ArithmeticError("Q43 vector and Gram paths differ")
    n = len(grid) - 1
    out = {
        "grid": grid.tolist(),
        "field_vs_static64": _switch(high, p @ Y, roles),
        "axis_vs_launch": _switch(begin, c, roles),
        "step_rescues": rescued,
        "step_losses": lost,
        "strict_flips": flips,
        "threshold_checks": checks,
        "mean_path": float(path.mean()),
        "mean_net": float(_norm(y - x).mean()),
        "mean_radians": float(rotation.mean()),
        "mean_speed": velocity / n,
        "mean_acceleration": acceleration / (n - 1),
        "mean_tv_path": float(tv.mean()),
        "mean_fisher_path": float(fisher.mean()),
        "mean_fisher_retracing": float(
            np.maximum(0, fisher - abs(_fisher(p) - phi_start)).mean() / 2
        ),
        "gram_error": err,
    }
    if full_checks:
        out.update(full_phi_checks=full_checks, full_phi_flips=full_flips)
    return out, y


def _via_reference(x, z, anchors, ref, axis, truth):
    """Diagnostic polyline through the nearest prototype in the common CLS frame."""
    picked = (_dot(x, axis) < 0).astype(int)
    selected = anchors[np.arange(len(x))[:, None], picked]
    x1, x2 = selected - x, z - selected
    a, b = _dot(x1, axis), _dot(x2, axis)
    p, q, r = (soft(64 * _keys(y, ref)) for y in (x, selected, z))
    f, g, h = map(_fisher, (p, q, r))
    net = _norm(x - z)
    path = _norm(x1) + _norm(x2)
    retrace = np.maximum(0, abs(g - f) + abs(h - g) - abs(h - f)) / 2
    if (net > path + 1e-12).any():
        raise ArithmeticError("embedding path shorter than chord")
    output = {
        "mean_length": float(path.mean()),
        "mean_tv_path": float(((abs(p - q) + abs(q - r)).sum(-1) / 2).mean()),
        "mean_fisher_retracing": float(retrace.mean()),
        "mean_margin_retracing": float(((abs(a) + abs(b) - abs(a + b)) / 2).mean()),
    }
    # Preserve error-conditioned distances to guard against stable reversals.
    for name, mask in (("correct", picked == truth), ("wrong", picked != truth)):
        output[name] = {
            "n": int(mask.sum()),
            "preserved": int((mask & ((_dot(z, axis) < 0) == picked)).sum()),
            "mean_length": float(path[mask].mean()) if mask.any() else None,
            "mean_net": float(net[mask].mean()) if mask.any() else None,
        }
    return output


def run(ref, queries, roles, returned=None, anchors=None):
    """Arrays indexed by registry, key/query and coordinate. Labels score only.

    Keys are in ssm_cross_panel.keys order. Optional anchors contain the two
    external receipt references per registry. Optional returned vectors are
    actual re-embeddings supplied by the caller's independently chosen decoder.
    """
    raw, q = np.asarray(ref, float), np.asarray(queries, float)
    truth = np.asarray(roles)
    if (
        raw.ndim != 3
        or raw.shape[1] != 16
        or not len(raw)
        or raw.shape[2] < 2
        or q.ndim != 3
        or not q.shape[1]
        or q.shape[::2] != raw.shape[::2]
        or truth.shape != q.shape[:2]
        or not np.isin(truth, [0, 1]).all()
    ):
        raise ValueError("expected matched 16-key fields, queries and binary senders")
    truth = truth.astype(int)
    r, x = _unit(raw), _unit(q)
    axis = (r[:, Y > 0] - r[:, Y < 0]).mean(1, keepdims=True)
    direction = axis
    if anchors is not None:
        anchors = np.asarray(anchors, float)
        if anchors.shape != (len(r), 2, r.shape[-1]):
            raise ValueError("expected two anchors per registry")
        anchors = _unit(anchors)
        direction = anchors[:, :1] - anchors[:, 1:]
    if (_norm(axis) < 1e-12).any() or (_norm(direction) < 1e-12).any():
        raise ValueError("degenerate axis")
    z = None
    if returned is not None:
        returned = np.asarray(returned, float)
        if returned.shape != q.shape:
            raise ValueError("unaligned returns")
        z = _unit(returned)
    out = {
        "queries": int(truth.size),
        "norm_range": [
            float(min(_norm(q).min(), _norm(raw).min())),
            float(max(_norm(q).max(), _norm(raw).max())),
        ],
        "decision_axis": "anchor" if anchors is not None else "key_mean",
        "probability": _probabilities(raw, q, r, x, truth, z),
    }
    schedules = {}
    for name, grid in _grids().items():
        result, y = _path(grid, x, r, truth, direction)
        schedules[name] = result
        if name == "golden":
            out["golden_tie"] = _margin_summary(x, y, direction, truth)
    schedules["golden_fixed64"], _ = _path(
        _grids()["golden"], x, r, truth, direction, True
    )
    out["schedules"] = schedules
    if z is not None:
        movement = _margin_summary(x, z, direction, truth)
        movement.update(
            mean_raw_distance=float(_norm(returned - q).mean()),
            mean_raw_radial_squared=float(((_norm(returned) - _norm(q)) ** 2).mean()),
            mean_raw_angular_squared=float(
                (_norm(returned) * _norm(q) * _norm(z - x) ** 2).mean()
            ),
            mean_unit_distance=float(_norm(z - x).mean()),
            mean_radians=float(np.arccos(np.clip(_dot(x, z), -1, 1)).mean()),
        )
        if anchors is not None:
            out["via_nearest"] = _via_reference(x, z, anchors, r, direction, truth)
            c = _dot(anchors.mean(1, keepdims=True), axis)
            out["offset_return"] = _margin_summary(x, z, axis, truth, c)
            # Compare the old offset at launch with the changed axis at return.
            query = _dot(z - x, axis)
            turn = _dot(z, direction - axis)
            residual = _dot(z, direction) - (_dot(x, axis) - c) - query - turn - c
            movement.update(
                mean_abs_query_term=float(abs(query).mean()),
                mean_abs_axis_term=float(abs(turn).mean()),
                mean_abs_offset_term=float(abs(c).mean()),
                identity_error=float(abs(residual).max()),
            )
        out["return"] = movement
    return out
