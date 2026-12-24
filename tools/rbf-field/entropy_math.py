"""Finite information diagnostics. Bits except Gaussian derivatives (nats)."""

import numpy as np
from scipy.special import logsumexp, softmax, xlogy, roots_hermitenorm


def distribution(p):
    p = np.asarray(p, float)
    if (
        p.ndim < 1
        or not p.size
        or not np.isfinite(p).all()
        or (p < 0).any()
        or not np.allclose(p.sum(-1), 1, rtol=0, atol=1e-10)
    ):
        raise ValueError("expected a probability distribution on the last axis")
    return p


def renyi(p, alpha=1):
    p = distribution(p)
    if alpha < 0 or np.isnan(alpha):
        raise ValueError("order")
    if alpha == 0:
        return np.log2((p > 0).sum(-1))
    if alpha == 1:
        return -xlogy(p, p).sum(-1) / np.log(2)
    if alpha == np.inf:
        return -np.log2(p.max(-1))
    with np.errstate(divide="ignore"):
        return logsumexp(alpha * np.log(p), axis=-1) / ((1 - alpha) * np.log(2))


def chain(p):
    """One distribution per query, ordered as event x direction x voice."""
    p = np.asarray(p, float)
    if p.ndim != 4 or p.shape[-2:] != (2, 2):
        raise ValueError("expected N x events x 2 x 2")

    def h(q):
        return renyi(q.reshape(len(q), -1))

    event = h(p.sum((2, 3)))
    directed = h(p.sum(3))
    joint = h(p)
    return np.column_stack([event, directed - event, joint - directed, joint])


def thermal(scores, beta):
    """Scores are negative energies. Center before scaling for translation invariance."""
    s = np.asarray(scores, float)
    if s.ndim != 2 or not np.isfinite(s).all() or not np.isfinite(beta) or beta < 0:
        raise ValueError("scores or precision")
    logits = beta * (s - s.max(1, keepdims=True))
    p = softmax(logits, axis=1)
    return p, (p * (logits - (p * logits).sum(1, keepdims=True)) ** 2).sum(1)


def codes(a):
    a = np.asarray(a)
    if not len(a):
        raise ValueError("empty sample")
    return np.unique(a.reshape(len(a), -1), axis=0, return_inverse=True)[1].ravel()


def h(*a):
    c = np.bincount(codes(np.column_stack(a)))
    return float(renyi(c / c.sum()))


def partition(y, v, z):
    """Empirical chain and deterministic bottleneck for a uniform row index."""
    z = codes(z)
    y = np.asarray(y)
    rate = h(z)
    event = h(z, y // 2) - rate
    residual = h(z, y) - rate
    joint = h(z, y, v) - rate
    info = h(y) - residual
    return dict(
        cells=int(z.max() + 1),
        rate=rate,
        semantic=info,
        voiceLeak=h(y, v) - h(y) - (joint - residual),
        event=event,
        direction=residual - event,
        voice=joint - residual,
        joint=joint,
        objective=rate - 2 * info,
    )


def processing(y, *path):
    """Check a deterministic channel at every edge before testing data processing."""
    prev = None
    info = []
    for state in path:
        z = codes(state)
        if len(z) != len(y):
            raise ValueError("unaligned path")
        if prev is not None and len(
            np.unique(np.column_stack([prev, z]), axis=0)
        ) != len(np.unique(prev)):
            raise ValueError("side input or inconsistent channel")
        info.append(h(y) + h(z) - h(y, z))
        prev = z
    if np.any(np.diff(info) > 1e-10):
        raise ArithmeticError("data processing")
    return info


def gaussian(signals, s, nodes=128):
    """Equiprobable four-form scalar channels. Integrate over true form and noise.

    First two forms share direction. Compute MI by expected log likelihood ratios
    and both posterior variances independently, including the within-voice spread.
    """
    r = np.asarray(signals, float)
    if (
        r.ndim != 2
        or r.shape[1] != 4
        or not np.isfinite(r).all()
        or s < 0
        or not np.isfinite(s)
    ):
        raise ValueError("four finite signals and nonnegative SNR required")
    noise, w = roots_hermitenorm(nodes)
    w = w / w.sum()
    q = r[:, None, None, :]
    obs = np.sqrt(s) * r[:, :, None, None] + noise[None, None, :, None]
    logits = -0.5 * (obs - np.sqrt(s) * q) ** 2
    logs = logits - logsumexp(logits, axis=-1, keepdims=True)
    p = np.exp(logs)

    def average(a):
        return (a @ w).mean(1)

    i = np.arange(4)
    own = logs[:, i, :, i].transpose(1, 0, 2)
    groups = logs.reshape(*logs.shape[:-1], 2, 2)
    lc = logsumexp(groups, axis=-1)
    same = lc[:, i, :, i // 2].transpose(1, 0, 2)
    m = (p * q).sum(-1)
    mc = (softmax(groups, axis=-1) * q.reshape(len(r), 1, 1, 2, 2)).sum(-1)
    return np.column_stack(
        [
            average(own + np.log(4)),
            average(same + np.log(2)),
            average((p * (q - m[..., None]) ** 2).sum(-1)),
            average((np.exp(lc) * (mc - m[..., None]) ** 2).sum(-1)),
        ]
    )


def rate_distortion(prior, cost, slope, tol=1e-11):
    """Blahut-Arimoto support point minimizing I + slope * distortion in bits."""
    prior = distribution(prior)
    cost = np.asarray(cost, float)
    if (
        prior.ndim != 1
        or cost.ndim != 2
        or len(cost) != len(prior)
        or not cost.size
        or not np.isfinite(cost).all()
        or (cost < 0).any()
        or not np.isfinite(slope)
        or slope < 0
    ):
        raise ValueError("source, distortion or slope")
    marginal = np.full(cost.shape[1], 1 / cost.shape[1])
    for _ in range(10000):
        with np.errstate(divide="ignore"):
            channel = softmax(np.log(marginal) - np.log(2) * slope * cost, axis=1)
        out = prior @ channel
        if np.abs(out - marginal).sum() < tol:
            return dict(
                bits=float(renyi(out) - prior @ renyi(channel)),
                distortion=float(prior @ (cost * channel).sum(1)),
            )
        marginal = out
    raise ArithmeticError("rate-distortion iteration did not converge")
