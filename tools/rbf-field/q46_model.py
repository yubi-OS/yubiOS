"""Q46: receiver, pre-purchase forecasts and two paid request orders."""

from pathlib import Path
from functools import lru_cache
import numpy as np
from scipy.special import expit
from group_math import unit
from group_bank import training, archive
from q45_freeze import ROOT, load, PhaseReader, Source
from q45_policy import read, describe, estimate, priority, acquire, logit, predict
from entropy_math import chain, thermal, renyi

OUT = ROOT.parent / "survival"
MODES = ("constant", "margin", "geometry", "full")


@lru_cache
def historical(group):
    return PhaseReader(training(group), True)


def matrix(w, name):
    return archive(w, name, load(w / (name + ".json")))


def bank(w):
    b = load(w / "bank.json")
    visible = np.array(b["visible"])
    ids = (2 * visible[:, None] + [0, 1]).ravel()
    return matrix(w, "keys").reshape(-1, 4, 1024)[visible], ids


def contrast(base, x, k):
    """One sign-reversing design per candidate event and observed vector."""
    raw = (x @ k.reshape(-1, 1024).T).reshape(len(x), len(k), 4)
    a, b, c, d = np.moveaxis(raw, 2, 0)
    voice = a + c - b - d
    interaction = a - c - b + d
    features = [a - c, b - d, voice * interaction, np.maximum(a, b) - np.maximum(c, d)]
    for name in ("native", "phase"):
        features.append(base[name][:, ::2] - base[name][:, 1::2])
    return np.stack(features, -1)


def fit_direction(rows):
    z = np.concatenate(rows)
    w = logit(np.r_[z, -z], np.repeat([1.0, 0.0], len(z)))
    w[0] = 0
    return w


def receiver(model, x, k, coef, scale):
    """Neither source, query, message ID nor bank permutation supplied."""
    base, _ = read(model, x, k)
    z = contrast(base, x, k)
    event = base["mean"].reshape(len(x), -1, 2).max(2).argmax(1)
    m = z[np.arange(len(x)), event] @ coef[1:]
    choices = {name: a.argmax(1) for name, a in base.items()}
    choices["cal"] = 2 * event + (m < 0)
    return choices, expit(np.abs(m) * scale)


def design(model, k):
    """Evaluate each possible wording with its neutral key as a proxy.
    Excludes actual emitted vectors, test queries and source replies.
    """
    x = k.reshape(-1, 1024)
    n = len(x)
    raw = x @ x.T
    idx = np.arange(n)
    e = idx // 4
    opposite = idx ^ 2
    sign = 1 - 2 * ((idx // 2) % 2)
    p, heat = thermal(raw, 64)
    terms = chain(p.reshape(n, -1, 2, 2))
    scores, ch = read(model, x, k)
    roles = sign[:, None] * ch[idx, e, 1:]
    flank = np.where(e[:, None] != e[None, :], raw, -np.inf).max(1)
    own = raw[idx, idx ^ 1]
    cross = raw[idx, idx ^ 3]
    geometry = np.column_stack(
        [
            1 - raw[idx, opposite],
            idx % 2,
            own,
            cross,
            flank,
            roles,
            1 - raw[idx, opposite] - own + cross,
            *[a[idx, idx // 2] - a[idx, (idx // 2) ^ 1] for a in scores.values()],
        ]
    )
    return np.column_stack([geometry, terms[:, :3], heat, renyi(p, 2)])


def pair_features(z):
    a = z.reshape(-1, 2, 2, z.shape[-1])
    return np.concatenate((a.mean(1), np.abs(a[:, 0] - a[:, 1])), axis=2).reshape(
        -1, z.shape[-1] * 2
    )


def dev(model, w):
    k, ids = bank(w)
    y = matrix(w, "returns").reshape(-1, 2, 1024)[ids].reshape(-1, 1024)
    scores, _ = read(model, y, k)
    i = np.arange(len(y))
    directed = contrast(scores, y, k)[i, i // 4] * (1 - 2 * (i // 2 % 2))[:, None]
    return k, y, directed, design(model, k)


def fit(model, blocks):
    coef = fit_direction([a[2] for a in blocks])
    z = np.vstack([a[3] for a in blocks])
    # Cross-fit survival targets to avoid fitting them to in-sample readback.
    hits = []
    for i, (k, y, _, _) in enumerate(blocks):
        w = fit_direction([a[2] for j, a in enumerate(blocks) if i != j])
        hits.append(receiver(model, y, k, w, 1)[0]["cal"])
    ok = np.concatenate([a == np.arange(len(a)) // 2 for a in hits])
    pred = np.concatenate(hits).reshape(-1, 2, 2)
    same = (pred[:, 0] == pred[:, 1]).ravel()
    swap = np.concatenate(
        [
            ((a == (np.arange(len(a)) // 2 ^ 1)).reshape(-1, 2, 2)).all(1).ravel()
            for a in hits
        ]
    )
    return dict(
        coef=coef,
        scale=1.0,
        constant=ok.mean(),
        margin=logit(z[:, :1], ok),
        geometry=logit(z[:, :-5], ok),
        full=logit(z, ok),
        swap=logit(pair_features(z), swap),
        collapse=logit(pair_features(z), same),
    )


def calibrate(policy, blocks):
    signed = np.concatenate([a[2] for a in blocks]) @ policy["coef"][1:]
    # Positive temperature preserves the orientation learned on fit.
    grid = np.geomspace(0.03125, 32, 121)
    loss = np.logaddexp(0, -signed[:, None] * grid).mean(0)
    policy["scale"] = float(grid[loss.argmin()])
    return policy


def forecast(model, k, policy):
    z = design(model, k)
    values = [
        np.full(len(z), policy["constant"]),
        predict(z[:, :1], policy["margin"]),
        predict(z[:, :-5], policy["geometry"]),
        predict(z, policy["full"]),
    ]
    pairs = np.stack(
        [predict(pair_features(z), policy[name]) for name in ("swap", "collapse")], 1
    )
    return np.stack(values, 1).reshape(-1, 2, len(values)), pairs.reshape(-1, 2, 2)


def restore(obj):
    if isinstance(obj, dict):
        return {k: restore(v) for k, v in obj.items()}
    return np.asarray(obj) if isinstance(obj, list) else obj


def proposal(model, w, policy):
    k, ids = bank(w)
    p, pairs = forecast(model, k, policy)
    x = matrix(w, "queries")
    scores, ch = read(model, x, k)
    z = describe(scores, ch, range(len(k)))["native"]
    old = restore(load(ROOT / "lock.json")["policy"])
    _, q = estimate(z, old["fits"]["native"], "both")
    ab = np.column_stack((z["first"], z["first"] ^ 1))
    fixed = priority(z, q, q[:, 1], "large", old["available"], 1)
    scaled = (
        priority(z, q, q[:, 1], "yield", old["available"], 1) * p[:, :, 3].max(1)[ab]
    )
    return dict(
        ids=ids, forecast=p, pair=pairs, choices=ids[ab], fixed=fixed, scaled=scaled
    )


def purchase(w, plan):
    raw = np.fromfile(w / "queries.f32", "<f4").reshape(-1, 1024)
    src = Source(raw, load(w / "source.json"), load(w / "bank.json")["events"])
    logs = {
        name: acquire(plan["choices"], plan[name], src.ask, 2 * len(raw))
        for name in ("fixed", "scaled")
    }
    return logs, src.sent


def pilot(model, root, blocks):
    deltas = []
    for i, (k, y, _, _) in enumerate(blocks):
        policy = fit(model, [a for j, a in enumerate(blocks) if j != i])
        plan = proposal(model, root / str(i), policy)
        log = purchase(root / str(i), plan)[0]["fixed"]
        outputs = receiver(model, y, k, policy["coef"], 1)[0]
        select = plan["forecast"][:, :, 3].argmax(1)
        ids = plan["ids"]
        delta = 0
        for _, t, r in log[:48]:
            if r == "yes":
                j = int(np.flatnonzero(ids == t)[0])
                delta += int(outputs["cal"][2 * j + select[j]] == j) - int(
                    outputs["mean"][2 * j] == j
                )
        deltas.append(delta / 96)
    sd = float(np.std(deltas, ddof=1))
    n = int(np.ceil((2.80 * sd / 0.05) ** 2))
    return dict(deltas=deltas, sd=sd, required=n, blocks=min(30, max(12, n)))
