"""Q48. Fit only on development blocks. No test truth enters any scoring function."""
import json
from pathlib import Path
from functools import lru_cache

import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp, expit, softmax
from group_bank import training
from group_math import unit
from phase_reader import PhaseReader
from q45_policy import read, predict, logit
from q48_data import block, D, FIT, CAL, digest, save

READERS = ("nearest", "native", "phase", "route", "scalar", "signed")


def load(f):
    return json.loads(f.read_text())


@lru_cache
def reference(root):
    for k, v in load(D / "protocol.json")["references"].items():
        if digest(root / "group" / k) != v:
            raise ValueError("reference drift")
    return PhaseReader(training(root / "group"), True)


def matrix(root, i):
    f = root / f"{i}.f32"
    a = np.fromfile(f, "<f4").reshape(-1, 1024)
    if len(a) != (45 if i == "prose" else 196):
        raise ValueError("shape")
    return unit(a.astype(float))


def inputs(root, i):
    a = matrix(root, i)
    keys, k, spare = a[:72].reshape(3, 6, 4, 1024)
    vis = np.array(block(i)[3])
    ids = (2*vis[:, None] + [0, 1]).ravel()
    return a[72:172], k[vis], ids, keys[vis], spare[vis], a[172:]


def labels(i, ids):
    t = np.r_[np.arange(96)//8, [-1]*4]
    states = block(i)[2]
    yes = np.array([j >= 0 and states[j//2] == "yes" for j in t])
    return t, np.isin(t, ids), yes


def factor(x, pole, s):
    if not np.isfinite(s) or s <= 0:
        raise ValueError("scale")
    h = x @ pole
    return 2*s/((1+h) + s*s*(1-h))


def margin(x):
    return np.diff(np.sort(x, axis=1)[:, -2:], axis=1).ravel()


def design(ref, x, bank, centers):
    # Arbitrary directed order. Every alternative has the same coefficients.
    raw = (x @ bank.reshape(-1, 1024).T).reshape(len(x), -1, 2)
    if not np.isfinite(raw).all():
        raise ValueError("nonfinite")
    base, _ = read(ref, x, bank)
    voice = x @ np.asarray(centers).T
    base["route"] = raw[np.arange(len(x)), :, voice.argmax(1)]
    weight = factor(bank, ref.pole, ref.Q).reshape(-1, 2)
    base["scalar"] = (-(1-raw)*weight).max(2)
    a, b = raw.transpose(2, 0, 1)
    rev = np.arange(a.shape[1]) ^ 1
    dr, ds = a-a[:, rev], b-b[:, rev]
    v = (voice[:, 0]-voice[:, 1])[:, None]
    # The order contrast changes sign under reversal, voice does not.
    features = np.stack([a, b, dr, ds, (dr-ds)*v, (dr+ds)*v, base["nearest"],
                         base["native"], base["phase"], base["scalar"]], -1)
    return base, features, raw


def conditional(x, y):
    z = x-x.mean(1, keepdims=True)
    sd = z.std((0, 1)).clip(1e-7)
    z /= sd

    def objective(w):
        scores = z @ w
        diff = softmax(scores, axis=1)
        diff[np.arange(len(y)), y] -= 1
        loss = (logsumexp(scores, axis=1)-scores[np.arange(len(y)), y]).sum()
        return loss + w @ w, np.einsum("ij,ijk->k", diff, z) + 2*w

    res = minimize(objective, np.zeros(x.shape[-1]), jac=True, method="L-BFGS-B")
    if not res.success:
        raise ArithmeticError(res.message)
    return res.x/sd


def scores(ref, x, k, lock):
    base, z, raw = design(ref, x, k, lock["centers"])
    base["signed"] = z @ lock["weights"]
    return {n: base[n] for n in READERS}, raw


def key_features(k):
    # Only candidate geometry. Neither alternative message is embedded here.
    a = k.reshape(-1, 2, 1024)
    cross = a @ a.transpose(0, 2, 1)
    rev = np.arange(len(a)) ^ 1
    contrast = 1-(a*a[rev]).sum(-1)
    mat = (a.reshape(-1, 1024) @ a.reshape(-1, 1024).T).reshape(len(a), 2, -1, 2)
    mat[np.arange(len(a)), :, np.arange(len(a)), :] = -np.inf
    return np.column_stack([cross[:, 0, 1], contrast, mat.max((2, 3))])


def offer(base, raw):
    top = base["native"].argmax(1)
    nearest = base["nearest"].argmax(1)
    allscores = raw.reshape(len(raw), -1)
    p = softmax(32*allscores, axis=1)
    signals = [margin(base[n]) for n in ("native", "phase", "nearest", "signed")]
    signals += [allscores.max(1), (p*p).sum(1), top == nearest,
                top == base["signed"].argmax(1)]
    return top, np.column_stack(signals)


def joint(p, a, b):
    # Axes J_default, J_alternative. One simplex ensures disjointness and marginals.
    p, a, b = np.broadcast_arrays(p, a, b)
    z = np.stack([(1-p)*(1-a), (1-p)*a, p*b, p*(1-b)], -1)
    if np.any(z < 0) or not np.allclose(z.sum(-1), 1):
        raise ValueError("invalid probability")
    return z


def train(root):
    ref = reference(root)
    xs, targets, voice = [], [], []
    for i in FIT:
        x, k, ids, *_ = inputs(root, i)
        voice.append(x[:96].reshape(-1, 2, 2, 1024).mean((0, 2)))
    centers = unit(np.mean(voice, 0))
    for i in FIT:
        x, k, ids, *_ = inputs(root, i)
        y, keep, _ = labels(i, ids)
        xs.append(design(ref, x[keep], k, centers)[1])
        targets.append((y[keep, None] == ids).argmax(1))
    z, y = np.vstack(xs), np.concatenate(targets)
    model = dict(centers=centers.tolist(), weights=conditional(z, y).tolist())
    pres, replies, keys, hits = [], [], [], []
    for i in FIT:
        x, k, ids, _, _, m = inputs(root, i)
        truth, _, yes = labels(i, ids)
        base, raw = scores(ref, x, k, model)
        top, feats = offer(base, raw)
        pres.append(feats)
        replies.append((ids[top] == truth) & yes)
        keys.append(key_features(k))
        ans = ((m @ k.reshape(-1, 1024).T).argmax(1)//2).reshape(12, 2)
        hits.append(ids[ans[ids]] == ids[:, None])
    f = np.vstack(keys)
    alt, default = np.vstack(hits).T
    model["yes"] = logit(np.vstack(pres), np.concatenate(replies).astype(float)).tolist()
    for n, sel, out in [("passive", np.ones(len(f), bool), default),
                        ("repair", ~default, alt), ("harm", default, ~alt)]:
        if not sel.any():
            raise ValueError("no training support")
        model[n] = logit(f[sel], out[sel].astype(float)).tolist()
    model["direct"] = np.linalg.solve(f.T@f+.1*np.eye(f.shape[1]),
                                      f.T@(alt.astype(float)-default)).tolist()
    # Calibrate a single open-set gate and temperature on disjoint blocks.
    positives, absent, logits, labels_cal = [], [], [], []
    for i in CAL:
        x, k, ids, *_ = inputs(root, i)
        truth, keep, _ = labels(i, ids)
        base, raw = scores(ref, x, k, model)
        sim = raw.max((1, 2))
        positives.extend(sim[keep])
        absent.extend(sim[~keep][:16])
        logits.append(base["signed"][keep])
        labels_cal.extend((truth[keep, None] == ids).argmax(1))
    pos, neg, u = np.array(positives), np.array(absent), np.vstack(logits)
    model["gate"] = float(max(sorted(set(positives+absent)), key=lambda t:
                              (np.mean(pos >= t) + np.mean(neg < t), t)))
    model["temperature"] = min([.25, .5, 1, 2, 4], key=lambda t:
        np.mean(logsumexp(u/t, axis=1)-u[np.arange(len(u)), labels_cal]/t))
    model["training"] = dict(passive=int(default.sum()), active=int(alt.sum()),
                             repairs=int((alt & ~default).sum()), harms=int((default & ~alt).sum()))
    return model


def propose(ref, x, k, lock, seed):
    base, raw = scores(ref, x, k, lock)
    top, feats = offer(base, raw)
    f = key_features(k)
    p, a, b = [predict(f, np.array(lock[n])) for n in ("passive", "repair", "harm")]
    table = joint(p, a, b)
    value = predict(feats, np.array(lock["yes"]))*p[top]
    order = np.argsort(-value, kind="stable")
    rng = np.random.default_rng(seed)
    fixed = order[:40]
    sample = rng.choice(order[40:], 10, replace=False)
    queues = dict(gap=np.argsort(-margin(base["native"]), kind="stable")[:50],
                  value=order[:50], uniform=rng.permutation(len(x))[:50],
                  audit=np.r_[fixed, sample])
    return dict(local=top.tolist(), table=table.round(10).tolist(),
                direct=(f @ lock["direct"]).round(10).tolist(),
                expected=value.round(10).tolist(),
                queues={key: list(map(int, v)) for key, v in queues.items()})
