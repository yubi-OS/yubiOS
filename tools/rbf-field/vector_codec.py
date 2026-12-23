"""RBF1 codec. Float bits, reversible integer grid, or supervised lossy grid."""

import argparse, hashlib, json, lzma, math, struct
from pathlib import Path
import numpy as np

S = 1 << 20
MAX = 1 << 27


def array(x):
    a = np.asarray(x)
    if a.ndim != 2 or min(a.shape) < 1 or a.shape[1] > 4096 or a.size > MAX:
        raise ValueError("expected a nonempty bounded row matrix")
    return a


def grid(a, b):
    a = array(a)
    if not 1 <= b <= 20 or not np.isfinite(a).all() or np.max(np.abs(a)) > 2:
        raise ValueError("grid requires finite entries in [-2,2] and 1..20 bits")
    return np.rint(a.astype(float) * 2**b).astype(np.int64)


def givens(i, j, x, y):
    # Map (x,y) to (r,0). Avoid a near-pi shear with a second rotation.
    theta = -math.atan2(y, x)
    n = 2 if abs(theta) > math.pi / 2 else 1
    a = round(-S * math.tan(theta / (2 * n)))
    b = round(S * math.sin(theta / n))
    return [(i, j, a, b)] * n


def transform(q, ops, inverse=False):
    z = np.array(q, dtype=np.int64, copy=True, order="F")
    if np.any((z > 2**30) | (z < -(2**30))):
        raise ValueError("grid overflow")
    for i, j, a, b in (reversed(ops) if inverse else ops):
        if not 0 <= i < j < z.shape[1] or max(abs(a), abs(b)) > S:
            raise ValueError("bad lifting step")
        for u, v, k in ((i, j, a), (j, i, b), (i, j, a)):
            delta = (k * z[:, v] + S // 2) // S
            z[:, u] += -delta if inverse else delta
        if np.any(np.abs(z[:, i]) > 2**30) or np.any(np.abs(z[:, j]) > 2**30):
            raise ValueError("lifting overflow")
    return z


def walsh(q, inverse=False):
    a = np.array(q, dtype=np.int64, copy=True)
    n = a.shape[1]
    if not n or n & (n - 1):
        raise ValueError("power of two width required")
    for k in (
        range(1, n.bit_length()) if inverse else range(n.bit_length() - 1, 0, -1)
    ):
        h = 1 << (k - 1)
        x, y = a[:, :h].copy(), a[:, h : 2 * h].copy()
        if inverse:
            a[:, h : 2 * h] = x - y // 2
            a[:, :h] = y + a[:, h : 2 * h]
        else:
            a[:, h : 2 * h] = x - y
            a[:, :h] = y + (x - y) // 2
    return a


def rotations(basis, start):
    # Left elimination of the transposed target. Q^T = D G_m ... G_1.
    a = basis.copy()
    ops = []
    for i in range(len(a)):
        for j in range(i + 1, len(a)):
            x, y = a[i, i], a[j, i]
            if not y:
                continue
            ops.extend(givens(i + start, j + start, x, y))
            c, s = x / math.hypot(x, y), y / math.hypot(x, y)
            a[[i, j]] = np.array([[c, s], [-s, c]]) @ a[[i, j]]
    return ops


def fit(x, labels, b=16, block=16):
    q = grid(x, b)
    d = q.shape[1]
    pole = np.mean(x, axis=0, dtype=float)
    if not np.linalg.norm(pole) or not 2 <= block <= 64:
        raise ValueError("pole/block")
    ops = []
    for j in range(1, d):
        ops.extend(givens(0, j, pole[0], pole[j]))
        pole[0] = math.hypot(pole[0], pole[j])
    z = transform(q, ops)
    for i in range(1, d, block):
        section = z[:, i : i + block].astype(float)
        centered = section - section.mean(0)
        _, vectors = np.linalg.eigh(centered.T @ centered)
        ops.extend(rotations(vectors[:, ::-1], i))
    coeff = transform(q, ops)
    labels = np.asarray(labels)
    if labels.shape != (len(q),):
        raise ValueError("training labels")
    within = sum(
        ((a - a.mean(0)) ** 2).sum(0)
        for a in (coeff[labels == k] for k in np.unique(labels))
    ) / len(q)
    score = (coeff.var(0) - within).clip(0) / (within + 1)
    return dict(
        version=1,
        width=d,
        b=b,
        ops=ops,
        dc=round(float(coeff[:, 0].mean())),
        fisher=score.tolist(),
    )


def canonical(obj):
    return json.dumps(
        obj, separators=(",", ":"), sort_keys=True, allow_nan=False
    ).encode()


def pack(obj):
    return lzma.compress(canonical(obj), preset=3)


def steps(model, precision):
    if not 0 < precision <= 4096:
        raise ValueError("precision")
    rank = (
        np.argsort(np.argsort(model["fisher"], kind="stable"), kind="stable")
        / model["width"]
    )
    bits = np.clip(
        5 + np.ceil(np.log2(precision)) + np.floor(4 * rank), 1, model["b"]
    ).astype(int)
    return 1 << (model["b"] - bits)


def encode(x, mode="float", model=None, precision=32):
    a = array(x)
    h = dict(mode=mode, shape=list(a.shape), version=1)
    if mode == "float":
        if a.dtype != np.dtype("<f4"):
            raise ValueError("float mode requires little endian float32")
        raw = np.ascontiguousarray(a).view(np.uint8).reshape(-1, 4).T.tobytes()
    elif mode in ("grid", "task"):
        if not model or model["width"] != a.shape[1]:
            raise ValueError("model width")
        h["model"] = hashlib.sha256(canonical(model)).hexdigest()
        z = transform(grid(a, model["b"]), model["ops"])
        z[:, 0] -= model["dc"]
        if mode == "task":
            h["precision"] = precision
            step = steps(model, precision)
            z = (z + step // 2) // step
        if np.max(np.abs(z)) >= 2**31:
            raise ValueError("coefficient overflow")
        raw = (
            np.ascontiguousarray(((z << 1) ^ (z >> 63)).T, dtype="<u4")
            .view(np.uint8)
            .reshape(-1, 4)
            .T.tobytes()
        )
    else:
        raise ValueError("mode")
    header = canonical(h)
    return (
        b"RBF1"
        + struct.pack("<I", len(header))
        + header
        + hashlib.sha256(header + raw).digest()
        + lzma.compress(raw, preset=3)
    )


def decode(payload, model=None):
    if payload[:4] != b"RBF1" or len(payload) < 40:
        raise ValueError("format")
    size = struct.unpack_from("<I", payload, 4)[0]
    if size > 4096 or len(payload) < 40 + size:
        raise ValueError("header")
    hdr = payload[8 : 8 + size]
    h = json.loads(hdr)
    n, d = h["shape"]
    if (
        h["version"] != 1
        or type(n) != int
        or type(d) != int
        or not (n > 0 and 0 < d <= 4096 and n * d <= MAX)
    ):
        raise ValueError("shape")
    stream = lzma.LZMADecompressor(memlimit=64 * 1024**2)
    raw = stream.decompress(payload[40 + size :], max_length=4 * n * d + 1)
    if (
        len(raw) != 4 * n * d
        or not stream.eof
        or stream.unused_data
        or hashlib.sha256(hdr + raw).digest() != payload[8 + size : 40 + size]
    ):
        raise ValueError("corrupt stream")
    u = np.frombuffer(raw, np.uint8).reshape(4, -1).T.copy()
    if h["mode"] == "float":
        return u.view("<f4").reshape(n, d)
    if (
        h["mode"] not in ("grid", "task")
        or not model
        or h["model"] != hashlib.sha256(canonical(model)).hexdigest()
    ):
        raise ValueError("wrong transform")
    v = u.view("<u4").reshape(d, n).T.astype(np.int64)
    z = (v >> 1) ^ -(v & 1)
    if h["mode"] == "task":
        z *= steps(model, h["precision"])
    z[:, 0] += model["dc"]
    return transform(z, model["ops"], True) / (2.0 ** model["b"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cmd", choices=["fit", "encode", "decode"])
    p.add_argument("src", type=Path)
    p.add_argument("dst", type=Path)
    p.add_argument("--labels", type=Path)
    p.add_argument("--model", type=Path)
    p.add_argument("--mode", default="float", choices=["float", "grid", "task"])
    p.add_argument("--precision", type=float, default=32)
    p.add_argument("--width", type=int, default=1024)
    a = p.parse_args()
    m = json.loads(lzma.decompress(a.model.read_bytes())) if a.model else None
    if a.cmd == "decode":
        raw = decode(a.src.read_bytes(), m).astype("<f4", copy=False).tobytes()
    else:
        x = np.fromfile(a.src, "<f4").reshape(-1, a.width)
        raw = (
            pack(fit(x, a.labels.read_text().splitlines()))
            if a.cmd == "fit"
            else encode(x, a.mode, m, a.precision)
        )
    with a.dst.open("xb") as f:
        f.write(raw)


if __name__ == "__main__":
    main()
