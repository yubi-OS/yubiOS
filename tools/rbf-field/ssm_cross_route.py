"""One chained S0–S12 route, with the same reference coordinates at each boundary."""

from collections import Counter

import numpy as np
import torch
from ssm_phase_geometry import H, edit, fourier, lens, soft

# Reference axes are (opening, actor, voice, roster position). Swap only the actor.
Y = np.tile(np.repeat([1.0, -1.0], 4), 2)
SWAP = np.arange(16) ^ 4
SOURCES = (
    "text",
    "cls",
    "frame",
    "prefix",
    "lens",
    "plane",
    "curve",
    "edit",
    "null",
    "walsh",
    "class",
    "field",
    "reader",
    "evidence",
    "words",
    "receiver",
)


def unit(x):
    return x / np.maximum(1e-14, np.linalg.norm(x, axis=-1, keepdims=True))


def lexical(ref, q):
    """S0 and S14 measure textual overlap only. No source overlap scores go to CLS."""

    def vector(s):
        s = s.lower()
        c = Counter(s[i : i + 3] for i in range(len(s) - 2))
        n = sum(x * x for x in c.values()) ** 0.5
        return {k: v / n for k, v in c.items()}

    r = list(map(vector, ref))
    return np.array(
        [
            [sum(a.get(k, 0) * v for k, v in b.items()) for b in r]
            for a in map(vector, q)
        ]
    )


def route(r, q):
    """Each step depends only on the preceding state and reference-only parameters."""
    if r.shape[0] != 16 or q.ndim != 2 or not len(q) or q.shape[1] != r.shape[1]:
        raise ValueError("expected sixteen keys and compatible query vectors")
    x = unit(np.vstack((r, q)).astype(float))
    if not np.isfinite(x).all() or np.any(np.linalg.norm(x, axis=1) < 0.99):
        raise ValueError("invalid vector")

    def score(v):
        return v[16:] @ v[:16].T

    obs = [score(x)]
    # Retain the reference mean separately for the spherical lift.
    mean = x[:16].mean(0)
    centered = x - mean
    _, sing, vt = np.linalg.svd(centered[:16], full_matrices=False)
    if sing[1] < 1e-8:
        raise ValueError("degenerate bank")
    x = unit(centered)
    obs.append(score(x))
    projection = x @ vt[:8].T
    bits = projection > np.median(projection[:16], axis=0)
    prev = 1
    for j in range(1, 9):
        curr = len(np.unique(bits[:16, :j], axis=0))
        if curr * curr < 2 * prev * prev:
            break
        prev = curr
    else:
        j = 9
    bits = bits[:, : j - 1]
    avg = bits[:16].mean(0)
    sd = bits[:16].std(0)
    if bits.shape[1] < 2 or sd.min() == 0:
        raise ValueError("degenerate prefix")
    z = (bits - avg) / sd
    # 3/4 squared norm on continuous coordinates, 1/4 on the binary address.
    x = np.column_stack((np.sqrt(0.75) * x, 0.5 * unit(z)))
    obs.append(score(x))
    # Axial dilation around the first principal direction, fixed across the bank.
    pole = np.r_[vt[0] * np.sign(vt[0, np.abs(vt[0]).argmax()]), np.zeros(z.shape[1])]
    x = lens(x, pole, 2**0.5)
    obs.append(score(x))
    # Carry continuous coordinates intact while lifting the bit address to S².
    _, ev, vh = np.linalg.svd(z[:16], full_matrices=False)
    axes = vh[:2].T / np.sqrt((ev[:2] ** 2).sum() / 16)
    v2 = (ev[:2] ** 2).sum() / (ev**2).sum()

    def lift(uv):
        norm = (uv * uv).sum(1, keepdims=True)
        return np.column_stack((2 * uv, 1 - norm)) / (1 + norm)

    def join(uv):
        # Radial weight after the lens is preserved, not reset.
        d = r.shape[1]
        return np.column_stack(
            (x[:, :d], np.linalg.norm(x[:, d:], axis=1, keepdims=True) * lift(uv))
        )

    uv = z @ axes
    obs.append(score(join(uv)))
    residual = np.zeros_like(uv[16:])
    if v2 >= 0.4:
        residual = fourier(uv[:16], uv[16:]) - uv[16:]
        uv[16:] += residual
    obs.append(score(join(uv)))
    changed, gain = edit(bits[16:], avg, sd, axes)
    # Apply the displacement to the fitted curve, preserving the residual.
    uv[16:] = ((changed - avg) / sd) @ axes + residual
    y = join(uv)
    k = score(y)
    obs.append(k)
    # Exact null expectation under uniform permutation of the reference slots.
    k = k - k.mean(1, keepdims=True)
    obs.append(k)
    c = k.reshape(-1, 2, 8) @ H / 8
    recovered = (c @ H).reshape(-1, 16)
    err = float(np.max(abs(k - recovered)))
    gram = y[:16] @ y[:16].T

    def tail(s):
        w = soft(4 * s)
        # Mean-fixed step from precision 4 to 8, then read the field at 8.
        return [s, w, soft(8 * (s + w @ gram) / 2)]

    obs.extend(tail(recovered))
    a = abs(c)
    a[:, :, 0] = c[:, :, 0]
    erased = tail((a @ H).reshape(-1, 16))
    return (
        np.stack(obs, axis=1),
        np.stack(erased, axis=1),
        {
            "depth": bits.shape[1],
            "gate": bool(v2 >= 0.4),
            "v2": float(v2),
            "walsh_error": err,
            "edits": int((gain > 0).sum()),
        },
    )


def components(k):
    """Each complex coordinate pairs the signed contrasts in two openings."""
    u = k.reshape(*k.shape[:-1], 2, 2, 4)
    gap = u[..., 0, :] - u[..., 1, :]
    return gap[..., 0, :] + 1j * gap[..., 1, :]


def expansion(z):
    """Offset phases depend only on relative phases. Swapping actors negates z."""
    i, j = np.triu_indices(4, 1)
    u = z / np.maximum(abs(z), 1e-12)
    cross = u[..., i] * u[..., j].conj()
    return np.concatenate((cross.real, cross.imag), axis=-1)


def response(z, m, explicit=False):
    a = expansion(z) @ np.array(m["turn"])
    w = np.array(m["weight"])
    if explicit:
        re = z.real * np.cos(a) - z.imag * np.sin(a)
        im = z.real * np.sin(a) + z.imag * np.cos(a)
        return (re @ w[0] - im @ w[1]) + 1j * (re @ w[1] + im @ w[0])
    return (z * np.exp(1j * a)) @ (w[0] + 1j * w[1])


def train(k, actors):
    """Fixed-epoch supervised learning. The native branch is a separate fit."""
    torch.set_num_threads(1)
    z = components(k)
    scale = float(np.sqrt(np.mean(abs(z) ** 2)))
    if scale < 1e-12:
        raise ValueError("no signal")
    x = torch.from_numpy(z / scale)
    signed = torch.from_numpy(1.0 - 2.0 * np.asarray(actors, dtype=float))
    phi = torch.from_numpy(expansion(z / scale))
    model = {"scale": scale}
    for name in ("linear", "adaptive", "magnitude", "real_gate"):
        w = torch.zeros((2, 4), dtype=torch.float64, requires_grad=True)
        t = torch.zeros((12, 4), dtype=torch.float64, requires_grad=True)
        opt = torch.optim.Adam([w, t], lr=0.03)
        for _ in range(160):
            opt.zero_grad()
            if name == "magnitude":
                logit = abs(x) @ w[0]
            elif name == "real_gate":
                logit = (
                    (x.real * w[0] + x.imag * w[1]) * (1 + torch.tanh(phi @ t))
                ).sum(-1)
            else:
                zeta = x if name == "linear" else x * torch.exp(1j * (phi @ t))
                logit = (zeta @ torch.complex(w[0], w[1])).real
            loss = torch.nn.functional.softplus(-signed * logit).mean() + 0.002 * (
                (w * w).sum() + (t * t).sum()
            )
            loss.backward()
            opt.step()
        model[name] = {"turn": t.detach().tolist(), "weight": w.detach().tolist()}
    return model


def read(k, model):
    z = components(k) / model["scale"]
    a = model["adaptive"]
    w = np.array(model["real_gate"]["weight"])
    return {
        "adaptive": response(z, a),
        "linear": response(z, model["linear"]),
        "real_gate": (
            (z.real * w[0] + z.imag * w[1])
            * (1 + np.tanh(expansion(z) @ model["real_gate"]["turn"]))
        ).sum(-1),
        "magnitude": abs(z) @ np.array(model["magnitude"]["weight"][0]),
        "explicit": response(z, a, True),
    }


def observe(k, model):
    return response(components(k) / model["scale"], model["adaptive"])
