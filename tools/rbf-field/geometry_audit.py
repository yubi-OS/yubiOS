"""Independent KLT, loss of pole orientation, native margins and all-branch Walsh checks."""

import sys
from pathlib import Path
import numpy as np
from scipy.linalg import eigh, solve_triangular
from ordered_reader import output
from integration_data import c
from vector_codec import fit, encode, decode


def walsh_all(x, inverse=False):
    # Unnormalised integer Hadamard on all subblocks. Exact halving is checked at each inverse step.
    n = x.shape[1]
    if x.ndim != 2 or n == 0 or n & (n - 1) or x.dtype.kind != "i":
        raise ValueError("integer power-of-two matrix")
    if np.max(x) > 2**61 // n or np.min(x) < -(2**61 // n):
        raise ValueError("width")
    a = np.array(x, dtype=np.int64, copy=True)
    stages = list(range(n.bit_length() - 1))
    for k in stages[::-1] if inverse else stages:
        pair = a.reshape(len(x), -1, 2, 2**k)
        l, r = pair[:, :, 0].copy(), pair[:, :, 1].copy()
        if inverse and ((l + r) % 2).any():
            raise ValueError("half-integer")
        pair[:, :, 0] = (l + r) // (1 + inverse)
        pair[:, :, 1] = (l - r) // (1 + inverse)
    return a


def run(w):
    R = c.unit(
        np.vstack(
            [
                np.fromfile(p, "<f4").reshape(-1, 1024)
                for p in sorted((w / "glosses").glob("*.f32"))[:8]
            ]
        )
    )
    rows, X, ref, te = c.bank()
    y = c.unit(X[te])
    pole = R.mean(0)
    pole /= np.linalg.norm(pole)

    def split(x):
        dc = x @ pole
        return dc, x - dc[:, None] * pole

    _, a = split(R)
    dc, t = split(y)
    s, U = eigh(a.T @ a / len(a))
    U = U[:, ::-1]
    z = t @ U
    err = np.linalg.norm(z @ U.T + dc[:, None] * pole - y, axis=1)
    assert max(err) < 1e-8
    # Covariance triangular whitening and its exact real-valued inverse, no integer claims.
    L = np.linalg.cholesky(a.T @ a / len(a) + np.eye(1024) * 1e-7)
    white = solve_triangular(L, t.T, lower=True)
    np.testing.assert_allclose((L @ white).T, t, atol=1e-10)
    grid = np.rint(y * 65536).astype(np.int64)
    h = walsh_all(grid)
    assert np.array_equal(grid, walsh_all(h, True))
    assert int(np.square(h).sum()) == 1024 * int(np.square(grid).sum())
    r = c.unit(X[ref])
    model = fit(r, [rows[j]["family"] for j in ref])
    scores = y @ r.T
    margin = np.diff(np.sort(scores, axis=1)[:, -2:], axis=1).flatten()
    cert = {}
    for p in [1, 32, 128]:
        q = c.unit(decode(encode(y, "task", model, p), model))
        safe = margin > 2 * np.linalg.norm(q - y, axis=1)
        flip = (q @ r.T).argmax(1) != scores.argmax(1)
        assert not (safe & flip).any()
        cert[str(p)] = dict(certified=int(safe.sum()), changed=int(flip.sum()))
    return dict(
        held=len(te),
        train=len(a),
        leading64=float(np.square(z[:, :64]).sum() / np.square(z).sum()),
        maxError=float(max(err)),
        walshRows=len(y),
        nearestReference=cert,
    )


if __name__ == "__main__":
    output(Path(sys.argv[2]), run(Path(sys.argv[1])))
