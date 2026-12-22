"""Frozen Q44 transport field. No outcomes or generated labels in the reader."""

import numpy as np
from scipy.special import softmax
from formation import chart
from formation_flow import top
import relations as rel


class Field:
    def __init__(self, frame):
        self.R = frame.x
        self.H = frame.hot
        self.T, rho = chart(self.R)
        self.Y = self.T(self.R)
        self.G = self.Y @ self.Y.T
        self.s = 32 * rho
        assert np.allclose(self.Y, frame.y)

    def weights(self, x):
        w = softmax(self.s * (self.T(x) @ self.Y.T), axis=1)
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


def face(p):
    return rel.unit(p - p.mean(-1, keepdims=True))
