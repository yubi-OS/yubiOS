"""Commuting role/voice operators, continuous frames and field stability."""

import numpy as np
from scipy.linalg import expm
from scipy.special import softmax
from decoder import lift

# Group elements 0, V, R, RV (XOR). Characters 1, R, V, RV.
H = np.array([[1, 1, 1, 1], [1, 1, -1, -1], [1, -1, 1, -1], [1, -1, -1, 1]], float)


def split(q):
    if q.shape[-2] != 4:
        raise ValueError("quartet")
    return (H.T @ q) / 4


def unit(x):
    n = np.linalg.norm(x, axis=-1, keepdims=True)
    if np.any(n < 1e-12) or not np.isfinite(n).all():
        raise ValueError("invalid row")
    return x / n


def rotate(x, angle):
    """Orthogonal plane action in adjacent channels."""
    z = np.asarray(x).reshape(*x.shape[:-1], -1, 2)
    a = np.asarray(angle)[..., None, None]
    return (np.cos(a) * z + np.sin(a) * z[..., ::-1] * np.array([-1, 1])).reshape(
        x.shape
    )


def resolution(x, p, u):
    return lift(x, p, np.exp(u))


def field(x, ref, beta=64):
    """Jacobian along the exact top covariance direction, via the Gram dual."""
    w = softmax(beta * (x @ ref.T), axis=1)
    G = ref @ ref.T
    v = w @ G
    M = G - v[:, None, :] - v[:, :, None] + (w * v).sum(1)[:, None, None]
    D = np.sqrt(w)
    lam = np.linalg.eigvalsh(M * D[:, None, :] * D[:, :, None])[:, -1]
    return w, beta * lam - 1


def propagate(a, drift, omega, dt):
    # Each observation has a real 2D drift, diagonal in this local basis.
    return np.stack(
        [
            expm(dt * np.array([[s, -omega], [omega, t]])) @ z
            for z, (s, t) in zip(a, drift, strict=True)
        ]
    )


class Representation:
    """Learn simultaneous reflection planes and an unconstrained ridge comparator."""

    def __init__(self, training):
        T = training.reshape(-1, 4, training.shape[-1])
        self.mean = T.mean((0, 1))
        Z = T - self.mean
        c = split(Z)
        # Give each nontrivial character the same rank. Polar orthogonalization
        # respects the ordering of all three groups of columns.
        axes = []
        for i in range(1, 4):
            _, _, v = np.linalg.svd(c[:, i], full_matrices=False)
            axes.append(v[:16].T)
        u, _, v = np.linalg.svd(np.hstack(axes), full_matrices=False)
        self.basis = u @ v
        self.sign = np.repeat(H[:, 1:], 16, axis=1)
        self.X = Z.reshape(-1, Z.shape[-1])
        self.kernel = np.linalg.inv(self.X @ self.X.T + 0.02 * np.eye(len(self.X)))
        self.Z = Z
        self.voice = self.kernel @ np.tile(H[:, 2], len(T))

    def parts(self, x):
        z = x - self.mean
        odd = [(z @ b) @ b.T for b in np.split(self.basis, 3, axis=1)]
        return np.stack([x - sum(odd), *odd], axis=-2)

    def apply(self, x, g):
        if g not in range(4):
            raise ValueError("group")
        z = x - self.mean
        return x + ((z @ self.basis) * (self.sign[g] - 1)) @ self.basis.T

    def ridge(self, x, g):
        diff = self.Z[:, np.arange(4) ^ g] - self.Z
        return x + (x - self.mean) @ self.X.T @ self.kernel @ diff.reshape(self.X.shape)

    def voice_logit(self, x):
        return (x - self.mean) @ self.X.T @ self.voice


def operator_diagnostics(m, x):
    out = {}
    for g, name in [(1, "voice"), (2, "role"), (3, "both")]:
        y = x[:, np.arange(4) ^ g]
        z = x.reshape(-1, x.shape[-1])
        target = y.reshape(z.shape)
        err = lambda a: float(np.linalg.norm(a - target) / np.linalg.norm(z - target))
        out[name] = {}
        for tag, a in [
            ("identity", z),
            ("orthogonal", m.apply(z, g)),
            ("ridge", m.ridge(z, g)),
        ]:
            fits = np.einsum("nkd,njd->nkj", unit(a).reshape(x.shape), x)
            out[name][tag] = dict(
                relativeError=err(a),
                targetFirst=int((fits.argmax(2) == (np.arange(4) ^ g)).sum()),
                beatsIdentity=int(
                    (
                        np.linalg.norm(a - target, axis=1)
                        < np.linalg.norm(z - target, axis=1) - 1e-10
                    ).sum()
                ),
            )
    return out


def trace(q):
    """All four observations are used only for the retrospective energy audit."""
    x = q.reshape(len(q) // 4, 4, -1)
    a = split(x)
    energy = (a * a).sum((0, 2))
    dif = x[:, 0:2] - x[:, 2:4]
    n = np.linalg.norm(dif, axis=-1)
    valid = (n > 1e-9).all(1)
    s = (dif[:, 0] * dif[:, 1]).sum(1)[valid] / n.prod(1)[valid]
    return dict(
        energy=(energy / len(x)).tolist(),
        directionDefined=int(valid.sum()),
        meanAlignment=float(s.mean()) if len(s) else None,
        interaction=(
            float(energy[3] / (energy[1] + energy[3]))
            if energy[1] + energy[3] > 1e-18
            else None
        ),
    )
