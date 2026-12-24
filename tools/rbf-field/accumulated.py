"""Finite-time gain on the same empirical trajectories as critical_modes."""

import numpy as np
from scipy.special import softmax
from scipy.fft import dct
from integration_data import c, save, unit
from vector_codec import grid as quantize, rotations, transform


def travel(R, x, s, basis=None):
    y = x.copy()
    if basis is not None:
        B = R @ basis
        product = np.eye(B.shape[1])
        local = []
    states = [y]
    for t, u in zip(s[:-1], s[1:], strict=True):
        w = softmax(t * (R @ y))
        a = 1 - t / u
        if basis is not None:
            residual = B - w @ B
            step = (1 - a) * np.eye(B.shape[1]) + (a * t) * (
                (residual.T * w) @ residual
            )
            product = step @ product
            local.append(np.linalg.eigvalsh(step)[-1])
        y = (1 - a) * y + a * (w @ R)
        states.append(y)
    if basis is None:
        return y
    return np.stack(states), product, local


def finite(R, x, s, basis, v):
    path, P, local = travel(R, x, s, basis)
    gains = np.linalg.svd(P, compute_uv=False)
    orthogonal = s[0] / s[-1]
    eps = 0.00001
    fd = (travel(R, x + eps * v, s) - travel(R, x - eps * v, s)) / (2 * eps)
    expected = basis @ (P @ (basis.T @ v)) + orthogonal * (v - basis @ (basis.T @ v))
    error = np.linalg.norm(expected - fd) / np.linalg.norm(fd)
    if error > 2e-5 or gains[0] > np.prod(local) * (1 + 1e-8):
        raise ValueError("trajectory derivative")
    return path, dict(
        gains=gains,
        orthogonalGain=orthogonal,
        multiplicity=len(x) - len(P),
        relativeError=error,
        localMax=max(local),
        upperBound=np.prod(local),
    )


def ordered(path, rng):
    # The DCT acts on the equally spaced log-precision axis.
    q = quantize(path.T, 16)
    ops = rotations(dct(np.eye(len(path)), axis=1, norm="ortho"), 0)
    z = transform(q, ops)
    np.testing.assert_array_equal(transform(z, ops, True), q)

    def fraction(y):
        e = (y.astype(float) ** 2).sum(0)
        return e[1:4].sum() / e[1:].sum()

    return dict(
        integerLow=fraction(z),
        permutedLow=fraction(transform(q[:, rng.permutation(len(path))], ops)),
    )


if __name__ == "__main__":
    R = c.Frame().x
    # The covariance range is in the span of all reference differences, at every time.
    Q = np.linalg.qr((R[1:] - R[0]).T, mode="reduced")[0]
    s = 2.0 ** np.arange(-1, 8.01, 0.5)
    _, X, _, test = c.bank()
    rng = np.random.default_rng(342)
    rows = []
    for i in range(0, len(test), 16):
        path, info = finite(
            R, unit(X[test[i]].astype(float)), s, Q, unit(rng.normal(size=R.shape[1]))
        )
        rows.append(dict(index=i, **info, **ordered(path, rng)))
    save("accumulated.json", dict(precision=s, rows=rows))
