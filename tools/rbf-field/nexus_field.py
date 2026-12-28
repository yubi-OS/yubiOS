"""Q43 field diagnostics in the exact span of each frozen list. No fitted weights.

For the compact file, index 0 is the source, 1..9 are original candidate
vectors, 10..14 are five matched reverse captions, and 15 is the fixed pole.
The last coordinate is a Gram index, not a truncated embedding dimension.
"""

import hashlib
import itertools
import json
import sys
from pathlib import Path

import numpy as np

EPS = 1e-10
ORIGINAL = ([1, 2, 3, 4, 5, 7, 8, 9], [6])
SIX = ([1, 2, 3, 4, 5, 9], [6])
BOTH = (SIX[0], [6, 10, 11, 12, 13, 14])
PAIR = ([1], [6])
COPIES = ([1] * 8, [6])


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(p):
    return json.loads(p.read_text())


def read(root):
    lock = load(root / "capture.json")
    if (
        digest(root / "geometry.npz") != lock["matrix"]
        or digest(root / "observations.json") != lock["observations"]
    ):
        raise ValueError("changed capture")
    with np.load(root / "geometry.npz", allow_pickle=False) as bank:
        upper = bank["upper"]
    if upper.shape != (lock["events"], 136) or not np.isfinite(upper).all():
        raise ValueError("dimensions")
    gram = np.empty((len(upper), 16, 16))
    i, j = np.triu_indices(16)
    gram[:, i, j] = gram[:, j, i] = upper
    if (
        np.max(abs(gram[:, np.arange(16), np.arange(16)] - 1)) > 1e-11
        or np.linalg.eigvalsh(gram).min() < -1e-10
    ):
        raise ValueError("not unit Gram")
    return gram


def lens(gram, power):
    if power <= 0:
        raise ValueError("power must be positive")
    h = gram[:, :-1, -1]
    factor = 2 * power / (1 + h + power**2 * (1 - h))
    raw = gram[:, :-1, :-1]
    return 1 - (1 - raw) * factor[:, :, None] * factor[:, None, :]


def scale(gram):
    # Each list gets its own robust scale using the same 36 original pairs.
    i, j = np.triu_indices(9, 1)
    median = np.median(2 * (1 - gram[:, i + 1, j + 1]), axis=1)
    if np.min(median) < 1e-12:
        raise ValueError("zero scale")
    return median


def dot(a, b):
    return np.sum(a * b, axis=1)


def sign(prob):
    return np.where(abs(prob - 0.5) <= EPS, 0, np.where(prob > 0.5, 1, -1))


def logsum(z):
    mx = z.max(1)
    return mx + np.log(np.exp(z - mx[:, None]).sum(1))


def path(gram, split=ORIGINAL, balanced=True, steps=7, multiplier=1.0):
    """Input is unlabelled. Both sides are nonempty. Positive means reverse."""
    left, right = split
    if not left or not right:
        raise ValueError("empty direction")
    idx = left + right
    g = gram[:, idx, :][:, :, idx]
    h = gram[:, 0, idx]
    n, k = len(g), len(left)
    prior = np.zeros(len(idx))
    if balanced:
        prior[k:] = np.log(k / len(right))
    s0 = np.broadcast_to(np.asarray(multiplier, dtype=float), (n,))
    if np.any(s0 <= 0):
        raise ValueError("invalid scale")

    def weights(z):
        raw = z + prior
        logw = raw - logsum(raw)[:, None]
        logA, logB = logsum(raw[:, :k]), logsum(raw[:, k:])
        ca = raw[:, :k] - logA[:, None]
        cb = raw[:, k:] - logB[:, None]
        w = np.exp(logw)
        m = np.einsum("bij,bj->bi", g, w)
        return w, logw, m, logB - logA, ca, cb

    grid = np.exp2(np.linspace(0, 7, steps + 1))
    z = h * s0[:, None]
    w, l, m, D, u, v = weights(z)
    start = D.copy()
    init_norm = dot(w, m)
    # y norm is propagated in the original Euclidean coordinates.
    norm2 = np.ones(n)
    length = np.zeros(n)
    total = np.zeros(n)
    fisher = np.zeros(n)
    spread = np.zeros(n)
    reinforce = np.zeros(n)
    adjust = np.zeros(n)
    delta = []
    mid = []
    paths = [w[:, k:].sum(1)]
    error = 0.0
    for s, t in itertools.pairwise(grid):
        step = (t - s) * s0
        a = 1 - s / t
        m2 = dot(w, m)
        ym = dot(w, z) / (s * s0)
        length += a * np.sqrt(np.maximum(0, norm2 + m2 - 2 * ym))
        norm2 = (1 - a) ** 2 * norm2 + a * a * m2 + 2 * a * (1 - a) * ym
        z = z + step[:, None] * m
        W, L, M, E, U, V = weights(z)
        jm = dot(W - w, L - l)
        err = dot(W, M) - m2 - 2 * jm / step - dot(W - w, M - m)
        error = max(error, float(np.max(abs(err))))
        ca, cb = np.exp(u), np.exp(v)
        aa = np.einsum("bi,bij,bj->b", ca, g[:, :k, :k], ca)
        bb = np.einsum("bi,bij,bj->b", cb, g[:, k:, k:], cb)
        ab = np.einsum("bi,bij,bj->b", ca, g[:, :k, k:], cb)
        spread += step * (bb - aa) / 2
        reinforce += step * (paths[-1] - 0.5) * (aa + bb - 2 * ab)
        adjust += dot(cb, v - V) - dot(ca, u - U)
        probs = W[:, k:].sum(1)
        total += jm / step
        fisher += 2 * np.abs(
            np.arcsin(np.sqrt(np.clip(probs, 0, 1)))
            - np.arcsin(np.sqrt(np.clip(paths[-1], 0, 1)))
        )
        delta.append(E - D)
        mid.append(dot(W, M) - m2)
        paths.append(probs)
        w, l, m, D, u, v = W, L, M, E, U, V
    if np.max(total - (1 - init_norm) / 2) > 1e-10:
        raise ArithmeticError("divergence bound")
    static = weights(h * (128 * s0)[:, None])[0][:, k:].sum(1)
    residual = float(np.max(abs(D - start - spread - reinforce - adjust)))
    if max(residual, error) > 1e-9:
        raise ArithmeticError("field identity")
    return {
        "p": paths[-1],
        "initial": paths[0],
        "probs": np.stack(paths, 1),
        "raw": static,
        "sign": sign(paths[-1]),
        "D": D,
        "start": start,
        "spread": spread,
        "reinforce": reinforce,
        "adjust": adjust,
        "mean_norm": np.sqrt(dot(w, m)),
        "state_length": length,
        "fisher": fisher,
        "velocity": (D - start) / (127 * s0),
        "changes": np.stack(delta, 1),
        "growth": np.stack(mid, 1),
        "identity_error": error,
        "odds_error": residual,
    }


def rate(a):
    return float(np.mean(a))


def num(x):
    return int(np.sum(x))


def repairs(hits, base):
    return {
        "correct": num(hits),
        "repairs": num(hits & ~base),
        "harms": num(base & ~hits),
    }


def summary(r, target, valid, base):
    hits = (r["sign"] == target) & valid
    correct = target[valid]
    rises = r["growth"][valid] > 1e-12
    wrongstep = r["changes"][valid] * correct[:, None] < -1e-12
    return dict(
        **repairs(hits, base),
        reverse=num(r["sign"] == 1),
        ties=num(r["sign"] == 0),
        initial_reverse=num(sign(r["initial"]) == 1),
        static_reverse=num(sign(r["raw"]) == 1),
        static_correct=num((sign(r["raw"]) == target) & valid),
        worse=num((sign(r["initial"]) == target) & ~hits & valid),
        better=num((sign(r["initial"]) != target) & hits),
        state_length=rate(r["state_length"]),
        role_fisher_length=rate(r["fisher"]),
        mean_abs_log_odds_rate=rate(abs(r["velocity"])),
        mean_signed_truth_rate=rate(r["velocity"][valid] * correct),
        growth_and_away=num(wrongstep & rises),
        valid_steps=int(wrongstep.size),
        reverse_mass_by_step=np.mean(r["probs"], axis=0).tolist(),
        mean_norm=rate(r["mean_norm"]),
        mean_max_mass=rate(0.5 + abs(r["p"] - 0.5)),
        confident_errors=num((abs(r["p"] - 0.5) > 0.4) & valid & ~hits),
        log_odds_terms={
            k: rate(r[k]) for k in ("start", "spread", "reinforce", "adjust", "D")
        },
        max_norm_identity_error=r["identity_error"],
        max_odds_error=r["odds_error"],
    )


def bootstrap(a, b, group):
    names, ids = np.unique(group, return_inverse=True)
    diff = np.bincount(ids, weights=a.astype(int) - b.astype(int))
    n = np.bincount(ids)
    rng = np.random.default_rng(5607)
    x = rng.integers(len(names), size=(10000, len(names)))
    return np.quantile(diff[x].sum(1) / n[x].sum(1), [0.025, 0.975]).tolist()


def evaluate(gram, obs, rows, reference=None):
    """All rules are fixed before scoring. Targets enter summary operations only."""
    n = len(rows)
    valid = np.array([r["valid"] for r in rows])
    target = np.array([1 if r.get("first") != r["truth"] else -1 for r in rows])
    keys = [o["key"] for o in obs]
    group = np.array([r["group"] for r in rows])
    correct = np.array([[j in r["correct_frames"] for j in range(9)] for r in rows])
    q56 = np.array([o["choices"]["q56"] for o in obs])
    offset = np.array([o["offset"] for o in obs])
    base = valid & (np.where(q56 == 5, 1, -1) == target)
    facts = correct[np.arange(n), q56]
    native = lens(gram, 1)
    out = {
        "lists": n,
        "correct_participants": num(valid),
        "available": num(correct.any(1)),
        "q56_roles": num(base),
        "q56_facts": num(facts),
    }
    native_scale = scale(native)
    for steps in [7, 28]:
        cases = {}
        for tag, split, balanced in [
            ("caption", ORIGINAL, False),
            ("direction", ORIGINAL, True),
            ("pair", PAIR, True),
            ("six", SIX, True),
            ("symmetric", BOTH, True),
            ("copies", COPIES, True),
        ]:
            r = path(native, split, balanced, steps)
            cases[tag] = r
            if reference is not None and tag in ("caption", "direction", "pair"):
                expected = np.array(
                    [reference[k]["steps"][str(steps)][tag] for k in keys]
                )
                if (
                    not np.array_equal(expected[:, 0], r["sign"])
                    or np.max(abs(expected[:, 1] - r["p"])) > 1e-9
                ):
                    raise ArithmeticError("independent replay")
                out["direct_max_mass_error"] = max(
                    out.get("direct_max_mass_error", 0.0),
                    float(np.max(abs(expected[:, 1] - r["p"]))),
                )
        c, d = cases["caption"]["sign"], cases["direction"]["sign"]
        if not np.allclose(
            cases["pair"]["p"], cases["copies"]["p"], rtol=0, atol=1e-10
        ):
            raise ArithmeticError("copy")
        if np.any(cases["pair"]["sign"] * sign(cases["pair"]["initial"]) < 0):
            raise ArithmeticError("pair")
        out[str(steps)] = {
            "switches": num((c == -1) & (d == 1)),
            "reverse_switches": num((c == 1) & (d == -1)),
            "exceptions": [
                r["id"] for r, x, y in zip(rows, c, d, strict=True) if (x, y) != (-1, 1)
            ],
            "arms": {k: summary(r, target, valid, base) for k, r in cases.items()},
        }
    out["scales"] = {}
    init = ORIGINAL[0]
    rho0 = np.sqrt(np.maximum(0, native[:, init, :][:, :, init].mean((1, 2))))
    for power in (0.5, 1.0, 2.0, 4.0):
        g = lens(gram, power)
        rho = np.sqrt(np.maximum(0, g[:, init, :][:, :, init].mean((1, 2))))
        match = native_scale / scale(g)
        st = {
            "rho": rate(rho),
            "lower_rho": num(rho < rho0 - 1e-12),
            "mean_dispersion": rate(1 - rho**2),
            "median_multiplier": float(np.median(match)),
        }
        out["scales"][str(power)] = st
        for rule, factor in (("raw", np.ones(n)), ("matched", match)):
            cases = {}
            for tag, split, balanced in [
                ("caption", ORIGINAL, False),
                ("direction", ORIGINAL, True),
                ("pair", PAIR, True),
                ("symmetric", BOTH, True),
            ]:
                cases[tag] = path(g, split, balanced, multiplier=factor)
            c, d = cases["caption"], cases["direction"]
            j = np.argmax(
                factor[:, None] * (g[:, 0, 1:10] - 1)
                + offset[:, None] * np.where(np.arange(9) == 5, -1, 1),
                axis=1,
            )
            if power == 1.0 and not np.array_equal(q56, j):
                raise ArithmeticError("native head mismatch")
            hit = valid & (np.where(j == 5, 1, -1) == target)
            complete = correct[np.arange(n), j]
            st[rule] = {
                "switches": num((c["sign"] == -1) & (d["sign"] == 1)),
                "frozen_role_head": repairs(hit, base),
                "frozen_full_head": repairs(complete, facts),
                "delta_role_interval": bootstrap(hit, base, group),
                "delta_fact_interval": bootstrap(complete, facts, group),
                "arms": {k: summary(r, target, valid, base) for k, r in cases.items()},
            }
    out["temperature"] = {
        str(s): {
            tag: summary(
                path(native, split, balanced, multiplier=s), target, valid, base
            )
            for tag, split, balanced in [
                ("caption", ORIGINAL, False),
                ("direction", ORIGINAL, True),
                ("symmetric", BOTH, True),
            ]
        }
        for s in (0.25, 4.0)
    }
    return out


def run(root):
    gram = read(root)
    obs = load(root / "observations.json")
    rows = load(root / "rows.json")
    panel = {digest_text(r["text"]): r for r in load(root / "panel.json")}
    direct = load(root / "direct.json") if (root / "direct.json").exists() else None
    if (
        len(obs) != len(rows)
        or len(obs) != len(panel)
        or len({o["key"] for o in obs}) != len(obs)
    ):
        raise ValueError("row count")
    for o, r in zip(obs, rows, strict=True):
        if panel[o["key"]]["id"] != r["id"]:
            raise ValueError("row order")
    out = {}
    for wave in ("primary", "factor"):
        which = [i for i, r in enumerate(rows) if r["panel"] == wave]
        eligible = [i for i in which if obs[i]["route"] == "event"]
        order = [obs[i]["gram"] for i in eligible]
        report = evaluate(
            gram[order],
            [obs[i] for i in eligible],
            [rows[i] for i in eligible],
            direct["rows"] if direct else None,
        )
        report["inputs"] = len(which)
        out[wave] = report
    if direct:
        out["independent"] = {k: direct[k] for k in ("maxima", "counts")}
    (root / "field.json").write_text(
        json.dumps(out, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"
    )


def digest_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


if __name__ == "__main__":
    run(Path(sys.argv[1]))
