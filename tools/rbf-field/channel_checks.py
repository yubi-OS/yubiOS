"""Auxiliary rate diagnostics. Classification and meaning stay separate from byte count."""

import sys
from pathlib import Path
import numpy as np
from scipy.fft import dct
from integration_data import get, c, unit
from ordered_reader import output
from ordered_train import digest
from ordered_score import cards_idx
from vector_codec import grid, transform, fit, decode, encode, pack
from fact_checks import score
from bridge_panel import f1


def interval(sc):
    # Quantized double exponential on signed 16-bit values plus one count per symbol.
    a = np.arange(-32768, 32769) - 0.5
    p = 0.5 * np.exp(-np.abs(a) / sc)
    y = np.where(a < 0, p, 1 - p)
    y[0] = 0
    y[-1] = 1
    return np.arange(65537) + np.rint(y * ((1 << 22) - 65536)).astype(np.int64)


def arithmetic(z, scales):
    """Reference integer arithmetic encoder and independent readback of emitted bits."""
    if np.max(np.abs(z)) >= 32768:
        raise ValueError("outside test alphabet")
    M = 1 << 32
    H = M // 2
    Q = M // 4
    N = 1 << 22
    out = []
    pending = 0
    lo, hi = 0, M - 1

    def emit(bit):
        nonlocal pending
        out.append(bit)
        out.extend([1 - bit] * pending)
        pending = 0

    for col, sc in zip(z.T, scales, strict=True):
        cdf = interval(sc)
        for a in col:
            k = int(a) + 32768
            w = hi - lo + 1
            hi = lo + w * int(cdf[k + 1]) // N - 1
            lo += w * int(cdf[k]) // N
            while True:
                if hi < H:
                    emit(0)
                    b = 0
                elif lo >= H:
                    emit(1)
                    b = H
                elif lo >= Q and hi < 3 * Q:
                    pending += 1
                    b = Q
                else:
                    break
                lo = 2 * (lo - b)
                hi = 2 * (hi - b) + 1
    pending += 1
    emit(int(lo >= Q))
    stream = np.packbits(out).tobytes()
    bits = iter(np.unpackbits(np.frombuffer(stream, np.uint8)).tolist())
    lo, hi, value = 0, M - 1, 0
    for _ in range(32):
        value = 2 * value + next(bits, 0)
    decoded = np.empty_like(z)
    for col, sc in zip(decoded.T, scales, strict=True):
        cdf = interval(sc)
        for j in range(len(col)):
            w = hi - lo + 1
            k = int(cdf.searchsorted(((value - lo + 1) * N - 1) // w, side="right")) - 1
            col[j] = k - 32768
            hi = lo + w * int(cdf[k + 1]) // N - 1
            lo += w * int(cdf[k]) // N
            while True:
                if hi < H:
                    b = 0
                elif lo >= H:
                    b = H
                elif lo >= Q and hi < 3 * Q:
                    b = Q
                else:
                    break
                lo = 2 * (lo - b)
                hi = 2 * (hi - b) + 1
                value = 2 * (value - b) + next(bits, 0)
    np.testing.assert_array_equal(decoded, z)
    return len(stream)


def run(w):
    rows, X, ref, test = c.bank()
    idx = test[cards_idx()]
    x = c.unit(X[idx])
    xx = []
    for item in get("integration/pretraining.json")[:8]:
        p = w / "glosses" / (item["start"] + ".f32")
        assert digest(p) == item["sha256"]
        xx.append(np.fromfile(p, "<f4").reshape(-1, 1024))
    aux = c.unit(np.vstack(xx))
    model = fit(aux, np.zeros(len(aux), int))
    z = transform(grid(aux, 16), model["ops"])
    z[:, 0] -= model["dc"]
    scale = np.maximum(1, np.round(np.abs(z).mean(0))).astype("<u4")
    y = transform(grid(x, 16), model["ops"])
    y[:, 0] -= model["dc"]
    size = arithmetic(y, scale)

    def energy(x):
        v = dct(x, axis=1, norm="ortho") ** 2
        return float(v[:, :64].sum() / v.sum())

    original = energy(x)
    shuffled = energy(x[:, np.random.default_rng(342).permutation(1024)])
    labels = [rows[i]["family"] for i in ref]
    # Task scoring uses the within-Schema fit. External directions alone have no labels.
    m = fit(c.unit(X[ref]), labels)
    reader = c.Reader(c.ARCHIVE, "E")
    import torch

    torch.set_num_threads(1)

    def read(q):
        out = reader(q)
        return dict(
            f1=float(np.mean([f1(rows[i]["text"], s) for i, s in zip(idx, out)])),
            cards=score(get("grounded/cards.json"), out),
            changed=sum(a != b for a, b in zip(base, out)),
        )

    base = reader(x)
    result = {"original": read(x)}
    for prec in [1, 32, 128]:
        payload = encode(x, "task", m, prec)
        q = unit(decode(payload, m).astype(float))
        result[str(prec)] = dict(
            **read(q),
            maxNativeLogitErrorBound=float(prec * np.linalg.norm(x - q, axis=1).max())
        )
    return dict(
        nFit=len(aux),
        modelBytes=len(pack(model)),
        laplaceBody=size,
        scalesBytes=scale.nbytes,
        ordinaryGrid=len(encode(x, "grid", model)),
        low64=original,
        permuted=shuffled,
        reading=result,
    )


if __name__ == "__main__":
    output(Path(sys.argv[2]), run(Path(sys.argv[1])))
