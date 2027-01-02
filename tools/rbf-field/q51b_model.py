"""Estimate the nuisance on the subject-position axis from one observation."""

import numpy as np
from q51_model import D as OLD

D = OLD.parent / "q51b"


def fit(pairs, ridge=0.01):
    # shape [historical pair, subject-first/second, coordinate]
    c = pairs.mean(1)
    mu = c.mean(0)
    diff = (pairs[:, 0] - pairs[:, 1]) / 2
    d = diff.mean(0)
    noise = c - mu
    residual = diff - d
    cov = noise.T @ noise + residual.T @ residual + ridge * np.eye(len(d))

    def normalize(v):
        return v / max(float(v @ d), 1e-16)

    direct = normalize(d)
    clean = normalize(np.linalg.solve(cov, d))
    # P_perp nuisance regression, preserving unit response to mean contrast
    return np.stack([mu, direct, direct - clean])


def factors(x, k, e, weights):
    # Canonical order, averaged over both actors and both voices in the pronoun keys.
    # The event is still chosen by the unchanged neutral-key search.
    h = k[:, 4:12].reshape(len(k), 2, 2, 2, -1)
    by_order = (h[:, 0] + h[:, 1, :, ::-1]).mean(1) / 2
    order = np.sign(np.einsum("ij,ij->i", x, (by_order[:, 0] - by_order[:, 1])[e]))
    scores = []
    for mu, w, b in weights:
        scores.append(((x - mu) @ np.stack([w, b], 1)).T)
    (sub, bias), (voice, vbias) = scores
    sign = order * np.sign(voice - vbias)
    # Subject margin in historical mean half-contrast units.
    return {
        "direct": sign * sub,
        "factor": sign * (sub - bias),
        "rawVoice": order * np.sign(voice) * (sub - bias),
        "subjectOnly": order * (sub - bias),
    }, np.stack([order, voice - vbias, sub, bias], 1)


def torch_check(x, k, e, weights, m):
    import torch

    a, b, w = [torch.as_tensor(t, dtype=torch.float64) for t in [x, k, weights]]
    # Enumerate reference matches by actual name ordering.
    sim = a @ b[:, 4:12].flatten(0, 1).T
    p = sim.reshape(len(a), -1, 8)[torch.arange(len(a)), torch.as_tensor(e)]
    order = (p[:, [0, 2, 5, 7]].sum(1) - p[:, [1, 3, 4, 6]].sum(1)).sign()
    t, v = [(a - u) @ (d - bias) for u, d, bias in w]
    other = (order * v.sign() * t).numpy()
    assert np.array_equal(np.sign(other), np.sign(m))
    return float(abs(other - m).max())
