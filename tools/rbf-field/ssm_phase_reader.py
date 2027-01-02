"""G1–G3. Fit on the original development archive only. No queue or verification access."""

import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import q50_data
import ssm_golden_panel as panel
from q53_data import sha
from q54_decoder import unit

# Columns correspond to masks over (orientation, voice, actor position).
H = np.array([[(-1) ** ((i & j).bit_count()) for j in range(8)] for i in range(8)])
SIDE = np.array([0, 0, 1, 1] + [0] * 4 + [1] * 4 + [0] * 4 + [1] * 4)
FLIP = np.arange(20).reshape(-1)
FLIP = np.r_[FLIP[:4] ^ 2, 4 + ((FLIP[4:] - 4) ^ 4)]


def read_block(z, key):
    return unit(np.frombuffer(z.read(f"{key}.f32"), "<f4").reshape(-1, 1024))


def checked(path):
    if sha(Path(path)) != panel.ARCHIVE:
        raise ValueError("Q50 archive mismatch")
    return ZipFile(path)


def development(path):
    with checked(path) as z:
        rows = np.stack([read_block(z, f"development/{i}") for i in range(40)]).reshape(
            40, 5, 54, 1024
        )
    refs = np.concatenate([rows[:, :, :4], rows[:, :, 6:22]], axis=2)
    # Run the two openings of both pronoun/name banks. Never use the opposite probe.
    q = rows[:, :, 22:].reshape(40, 5, 2, 2, 8, 1024).transpose(0, 1, 3, 2, 4, 5)
    return refs, q.reshape(40, 5, 2, 16, 1024)


def retrospective(path):
    data = []
    with checked(path) as z:
        for i in range(q50_data.N):
            texts, _, _, ids = q50_data.block(i)
            if json.loads(z.read(f"{i}.json")) != texts:
                raise ValueError("Q50 order")
            a = read_block(z, i)
            data.append(
                (
                    a[:100].reshape(5, 20, 1024),
                    a[120:216].reshape(6, 2, 8, 1024)[ids[::2] // 2],
                    a[220:300].reshape(5, 2, 8, 1024),
                    a[300:380].reshape(5, 2, 8, 1024),
                    a[380:].reshape(5, 2, 1024),
                )
            )
    return dict(
        zip(
            ("reference", "primary", "repeat", "ordinal", "return"),
            map(np.stack, zip(*data, strict=True)),
            strict=True,
        )
    )


def retrieve(ref, q):
    """Each query independently chooses the event with the closest key."""
    n, e, k, d = ref.shape
    if k != 20 or q.shape[0] != n or q.shape[-1] != d:
        raise ValueError("reference layout")
    sims = (q.reshape(n, -1, d) @ ref.reshape(n, e * k, d).transpose(0, 2, 1)).reshape(
        -1, e, k
    )
    if not np.isfinite(sims).all():
        raise ValueError("nonfinite similarity")
    event = sims.max(2).argmax(1)
    return event, sims[np.arange(len(event)), event]


def divide(x, y):
    return np.divide(x, y, out=np.zeros_like(x, dtype=float), where=y > 0)


def components(h):
    s = h[:, 4:].reshape(-1, 2, 8) @ H / 8
    a, b = s[:, :, 1:4], s[:, :, 5:8]
    prod = a * b
    power = a * a + b * b
    U, V = divide(a * a - b * b, power), divide(2 * prod, power)
    D = divide(2 * prod, (s[:, :, 1:] ** 2).sum(2, keepdims=True))

    def cols(*args):
        return np.column_stack([x.reshape(len(h), -1) for x in args])

    gold = U - 0.5 * V
    # The direct signed term enters only the named direct and combined arms.
    return {
        "direct": s[:, :, 4],
        "raw": cols(prod),
        "D": cols(D),
        "V": cols(V),
        "U": cols(U),
        "gold": cols(gold),
        "odd": cols(-V / 2),
        "equal": cols(U - V),
        "double": cols(U - 2 * V),
        "quadratic": cols(a * a, prod, b * b),
        "V_U": cols(V, U),
        "V_gold": cols(V, gold),
        "D_gold": cols(D, gold),
        "combined": cols(s[:, :, 4], D, V),
        "combined_gold": cols(s[:, :, 4], D, V, gold),
    }


def fit(path):
    refs, q = development(path)
    event, h = retrieve(refs, q)
    y = np.tile(np.repeat([1.0, -1.0], 16), 200)
    models = {}
    for name, x in components(h).items():
        mu = x.mean(0)
        sd = x.std(0)
        if np.any(sd == 0):
            raise ValueError("constant column")
        u = (x - mu) / sd
        # Minimize mean squared error plus .01 times the squared slope norm.
        coef = np.linalg.solve(
            u.T @ u / len(u) + 0.01 * np.eye(u.shape[1]), u.T @ y / len(u)
        )
        models[name] = [v.tolist() for v in (mu, sd, coef)]
    return {
        "zip": panel.ARCHIVE,
        "rows": len(y),
        "retrieved": int((event == np.tile(np.repeat(np.arange(5), 32), 40)).sum()),
        "models": models,
    }


def scores(h, fit):
    """Positive favors the first orientation in a local bank. Zero picks the first."""
    f = components(h)
    out = {}
    for name, (mu, sd, coef) in fit["models"].items():
        out[name] = ((f[name] - mu) / sd) @ coef
    out["nearest"] = h[:, SIDE == 0].max(1) - h[:, SIDE == 1].max(1)
    scale = 64 * (h - h.max(1, keepdims=True))
    w = np.exp(scale)
    w = w / w.sum(1, keepdims=True)
    sign = 1 - 2 * SIDE
    out["gibbs"] = w @ sign
    out["euler"] = (w @ np.exp(1j * np.pi * SIDE)).real
    logp = [np.log(w[:, SIDE == i].sum(1)) for i in (0, 1)]
    out["logistic"] = np.tanh((logp[0] - logp[1]) / 2)
    # Relative phase across the two banks and three pairs. Same scalar real projection.
    theta = np.tile([0, np.pi / 5, np.pi / 4], 2)
    c = (f["V"] - fit["models"]["V"][0]) / fit["models"]["V"][1] * fit["models"]["V"][2]
    out["phase"] = (c @ np.exp(1j * theta)).real
    out["cosine"] = c @ np.cos(theta)
    out["halfturn"] = (c @ np.exp(1j * np.full(6, np.pi))).real
    out["unsigned"] = np.abs(out["V"])
    return out


def predict(ref, q, fit):
    event, h = retrieve(ref, q)
    normal = scores(h, fit)
    swapped = scores(h[:, FLIP], fit)
    decisions = {name: 2 * event + (s < 0) for name, s in normal.items()}
    controls = {
        k: {
            "ties": int((v == 0).sum()),
            "flip_fail": int(((v < 0) == (swapped[k] < 0)).sum()),
            "signed_mean_abs": float(np.mean(np.abs(v))),
        }
        for k, v in normal.items()
    }
    residual = {
        a + "_" + b: float(np.max(np.abs(normal[a] - normal[b])))
        for a, b in [
            ("V", "odd"),
            ("gibbs", "logistic"),
            ("gibbs", "euler"),
            ("phase", "cosine"),
        ]
    }
    return decisions, controls, residual
