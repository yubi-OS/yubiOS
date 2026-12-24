"""Direction-preserving hypothesis reader. Query rows never interact."""

import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp, softmax

from group_math import unit
from phase_math import channels, power, characters
from group_math import H

# Shape of the descriptor tail: frame, tensor depth, channel.
SHAPE = (2, 3, 3)
FITS = ("phase", "native", "inverse", "depth0", "depth1", "linearRole", "product")
MODES = (*FITS, "reverseProduct", "dropProduct", "power")


def reciprocal(x, pole, Q):
    """r -> 1/(Qr), with continuous extension exchanging the two poles."""
    if not np.isfinite(Q) or Q <= 0:
        raise ValueError("positive radial scale required")
    h = x @ pole[..., None]
    a = Q * Q * (1 - h)
    b = 1 + h
    return (2 * Q * (x - h * pole) + (a - b) * pole) / (a + b)


def orbit(x, bank, pole, Q):
    if (
        x.ndim != 2
        or x.shape[1] != 1024
        or bank.ndim != 3
        or bank.shape[1:] != (4, 1024)
        or not len(bank)
    ):
        raise ValueError("expected [n,1024] and [events,4,1024]")
    q, k = unit(x), unit(bank).reshape(-1, 1024)
    for a, b in [(q, k), (reciprocal(q, pole, Q), reciprocal(k, pole, Q))]:
        yield (a @ b.T).reshape(len(q), -1, 4)


def features(x, bank, pole, Q):
    # Gram evaluation of z -> z tensor z; no explicit 1024^4 allocation.
    blocks = []
    for scores in orbit(x, bank, pole, Q):
        depths = []
        for _ in range(3):
            depths.append(channels(scores))
            scores = scores * scores
        blocks.append(np.stack(depths, axis=-2))
    return np.stack(blocks, axis=-3)


def native_mask(depth, product):
    keep = np.zeros(SHAPE, bool)
    if depth not in (0, 1, 2):
        raise ValueError("depth")
    keep[0, : depth + 1, : 3 if product else 2] = True
    return keep


def mask(mode):
    keep = np.ones(SHAPE, bool)
    if mode == "native":
        keep[1] = False
    elif mode == "inverse":
        keep[0] = False
    elif mode == "depth0":
        keep[:, 1:] = False
    elif mode == "depth1":
        keep[:, 2:] = False
    elif mode == "linearRole":
        keep[:, :, 2] = False
    elif mode == "product":
        keep[:, :, 1] = False
    elif mode != "phase":
        raise ValueError(mode)
    return keep


def fit(z, target, keep):
    f = z[..., keep]
    n = len(f)
    flat = f.reshape(n, -1, f.shape[-1])

    def objective(w):
        scores = flat @ w
        diff = softmax(scores, axis=1)
        diff[np.arange(n), target] -= 1
        loss = np.mean(logsumexp(scores, axis=1) - scores[np.arange(n), target])
        grad = np.einsum("ni,nij->j", diff, flat) / n
        return loss + 0.001 * (w @ w), grad + 0.002 * w

    ans = minimize(
        objective,
        np.zeros(flat.shape[-1]),
        jac=True,
        method="L-BFGS-B",
        options=dict(maxiter=1000, gtol=1e-9, ftol=1e-13),
    )
    if not ans.success:
        raise RuntimeError(ans.message)
    w = np.zeros(SHAPE)
    w[keep] = ans.x
    return w


class PhaseReader:
    def __init__(self, train, all_fits=False):
        train = unit(np.asarray(train, float))
        keys = train[0]
        self.pole = unit(keys.mean((0, 1)))
        h = keys @ self.pole
        self.Q = float(1 / np.mean((1 - h) / (1 + h)))
        q = train[1:].reshape(-1, 1024)
        a = features(q, keys, self.pole, self.Q)
        # Only the constant character admits an additive offset.
        self.center = np.zeros(SHAPE)
        self.center[..., 0] = a[..., 0].mean((0, 1))
        self.scale = np.maximum(
            np.sqrt(np.mean((a - self.center) ** 2, axis=(0, 1))), 1e-8
        )
        design = self.design(a)
        targets = np.tile(np.arange(2 * len(keys)).repeat(2), len(train) - 1)
        self.weights = {
            k: fit(design, targets, mask(k)) for k in (FITS if all_fits else ("phase",))
        }

    def design(self, a):
        z = (a - self.center) / self.scale
        return np.stack([z, z * [1, -1, -1]], axis=2)

    def describe(self, x, bank):
        return self.design(features(x, bank, self.pole, self.Q))

    def logits(self, x, bank, mode="phase", design=None):
        if mode == "power":
            s = next(orbit(x, bank, self.pole, self.Q))
            # Even the entire power vector cannot break a role tie.
            return np.repeat((100 * power(s).sum(-1))[..., None], 4, axis=-1)
        if mode in ("reverseProduct", "dropProduct"):
            w = self.weights["phase"].copy()
            w[..., 2] *= -1 if mode == "reverseProduct" else 0
        else:
            w = self.weights[mode]
        z = self.describe(x, bank) if design is None else design
        directions = np.einsum("nedijk,ijk->ned", z, w)
        # Same logit for both voices. Render the canonical active proposal.
        return np.repeat(directions, 2, axis=-1)


class NativeReader(PhaseReader):
    """Exploratory native-frame controls, including an independent voice axis."""

    def __init__(self, train, kind="anchor", depth=2):
        if kind not in ("role", "local", "anchor"):
            raise ValueError(kind)
        self.kind = kind
        train = unit(np.asarray(train, float))
        keys = train[0]
        self.origin = keys.mean((0, 1))
        self.axis = unit((keys * H[None, :, 2, None]).mean((0, 1)))
        self.pole = unit(self.origin)
        self.Q = 1.0
        q = train[1:].reshape(-1, 1024)
        a = self.values(q, keys)
        self.center = np.zeros(SHAPE)
        self.center[..., 0] = a[..., 0].mean((0, 1))
        self.scale = np.maximum(
            np.sqrt(np.mean((a - self.center) ** 2, axis=(0, 1))), 1e-8
        )
        targets = np.tile(np.arange(2 * len(keys)).repeat(2), len(train) - 1)
        self.weights = {
            kind: fit(self.design(a), targets, native_mask(depth, kind != "role"))
        }

    def voice(self, x):
        return (unit(x) - self.origin) @ self.axis

    def values(self, x, bank):
        s = next(orbit(x, bank, self.pole, self.Q))
        a = np.zeros((*s.shape[:2], *SHAPE))
        if self.kind == "anchor":
            sign = np.sign(self.voice(x))[:, None] * np.sign(
                characters(self.voice(bank))[:, 2]
            )
        for i in range(3):
            z = channels(s)
            if self.kind == "anchor":
                z[..., 2] = sign * characters(s)[..., 3]
            a[..., 0, i, :] = z
            s = s * s
        return a

    def describe(self, x, bank):
        return self.design(self.values(x, bank))

    def logits(self, x, bank, mode="anchor", design=None):
        if mode == "reverseAnchor" and self.kind == "anchor":
            z = self.describe(x, bank) if design is None else design
            return super().logits(x, bank, "anchor", z * [1, 1, -1])
        if mode != self.kind:
            raise ValueError("wrong native fit")
        return super().logits(x, bank, mode, design)
