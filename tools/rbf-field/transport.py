"""Class-balanced transport with explicit historical Q44 replay. No outcomes or generated labels in the reader."""

import numpy as np
from scipy.special import softmax
from formation import chart
from formation_flow import top


def log_reference_prior(H, prior="equal"):
    """Mass per reference for a partition. Historical Q44 treated each row equally."""
    H = np.asarray(H)
    if H.ndim != 2 or not np.isin(H, [0, 1]).all() or not (H.sum(1) == 1).all():
        raise ValueError("expected one family per reference")
    counts = H.sum(0)
    if not counts.size or not (counts > 0).all():
        raise ValueError("every class needs a reference")
    if isinstance(prior, str):
        if prior == "empirical":
            return np.zeros(len(H))
        if prior != "equal":
            raise ValueError("unknown prior")
        prior = np.ones(len(counts)) / len(counts)
    p = np.asarray(prior, float)
    if p.shape != counts.shape or not (p > 0).all() or not np.isclose(p.sum(), 1):
        raise ValueError("expected positive class probabilities")
    return np.log(H @ (p / counts))


class Field:
    def __init__(self, frame, *, prior="equal"):
        self.R = frame.x
        self.H = np.asarray(frame.hot)
        self.log_prior = log_reference_prior(self.H, prior)
        self.T, rho = chart(self.R)
        self.Y = self.T(self.R)
        self.G = self.Y @ self.Y.T
        self.s = 32 * rho
        assert np.allclose(self.Y, frame.y)

    def weights(self, x):
        w = softmax(self.s * (self.T(x) @ self.Y.T) + self.log_prior, axis=1)
        p = w @ self.H
        if not np.allclose(p.sum(1), 1):
            raise ValueError("occupancy leak")
        return w, p

    def observe(self, x):
        w, p = self.weights(x)
        eig = np.array([top(self.Y, self.G, v)[0] for v in w])
        g = self.s * eig - 1
        # Limit the share of a downstream deviation to a quarter after local gain.
        carry = 0.25 / (1 + np.maximum(0, g))
        return p, g, carry


def protect(value, target, growth, carry):
    """Retain an agreeing, stronger downstream score on contracting rows."""
    return np.where(
        (value * target > 0) & (abs(value) >= abs(target)) & (growth <= 0),
        value,
        target + carry * (value - target),
    )


def axis_write(h, axis, desired):
    """Set the projection of a paired activation difference onto one unit vector."""
    diff = h[:, 0] - h[:, 1]
    move = (desired - diff @ axis)[:, None] * axis / 2
    return h + np.stack([move, -move], axis=1)
