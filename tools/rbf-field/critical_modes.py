"""Classical dispersion controls, reference-flow clock and learned decoder interventions."""

import numpy as np
import torch
from torch import nn
from scipy.special import softmax
from scipy.fft import dct
from integration_data import c, save, unit
from formation_flow import top
from transport import Field


def dispersion(J, d, L):
    if min(d) <= 0:
        raise ValueError("diffusivity")
    return np.linalg.eigvals(
        np.asarray(J)[None] - np.asarray(L)[:, None, None] * np.diag(d)
    ).real.max(1)


def control():
    J = [[1, -2], [2, -3]]
    result = {}
    for n in (4, 32):
        l = 4 * np.sin(np.pi * np.arange(n // 2 + 1) / n) ** 2
        for label, d in [("equal", [1.0, 1.0]), ("unequal", [1.0, 16.0])]:
            a = dispersion(J, d, l)
            result[label + str(n)] = dict(
                laplacian=l,
                growth=a,
                uniformStable=a[0] < 0,
                finiteMode=bool(a[0] < 0 and max(a[1:]) > 0),
            )
    return result


@torch.no_grad()
def first(reader, x):
    values = []
    handle = reader.model.layers[0].norm2.register_forward_hook(
        lambda m, args, h: values.append(h.detach())
    )
    try:
        enc = reader.frame.encode(x, True)
        ids = torch.ones((len(x), 1), dtype=torch.long)
        reader.model(enc, ids, tail=True)
        return values[0], reader.model.memory(enc)
    finally:
        handle.remove()


@torch.no_grad()
def second(model, h, m):
    layer = model.layers[1]
    kv = torch.cat((m, h), 1)
    # Only the four query outputs are needed. All four share the same clean prefix.
    a = layer.self_attn(h[:, 1:], kv, kv, need_weights=False)[0]
    h = layer.norm1(h[:, 1:] + a)
    return layer.norm2(h + layer._ff_block(h))


@torch.no_grad()
def jac(model, h, m, eps=0.002):
    n = h.shape[-1] * 4
    delta = torch.eye(n).view(n, 4, -1)

    def step(sign):
        x = h.repeat(n, 1, 1)
        x[:, 1:] += sign * eps * delta
        return second(model, x, m.expand(n, -1, -1)).reshape(n, n)

    return ((step(1) - step(-1)) / (2 * eps)).numpy().astype(float).T


def modes(J):
    d = len(J) // 4
    F = np.kron(np.fft.fft(np.eye(4), norm="ortho"), np.eye(d))
    M = (F @ J @ F.conj().T).reshape(4, d, 4, d)
    block = np.stack([M[k, :, k] for k in range(4)])
    gain = np.linalg.svd(block, compute_uv=False)[:, 0]
    leakage = 1 - (np.abs(block) ** 2).sum() / (np.abs(M) ** 2).sum()
    return gain, leakage


def sparse(h):
    torch.manual_seed(342)
    model = nn.Sequential(nn.Linear(48, 96), nn.ReLU(), nn.Linear(96, 48))
    opt = torch.optim.Adam(model.parameters(), lr=0.006)
    y = h[:, 1:].reshape(-1, 48)
    for _ in range(100):
        a = model[:2](y)
        loss = (model[2](a) - y).square().mean() + 0.04 * a.mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
        with torch.no_grad():
            model[2].weight.copy_(nn.functional.normalize(model[2].weight, dim=0))
    return model.eval()


@torch.no_grad()
def intervene(reader, h, m, sae, J, rng):
    # Compare the largest right singular mode with the active sparse features.
    _, _, vt = np.linalg.svd(J, full_matrices=False)
    v = vt[0].reshape(4, 48)
    a = sae[:2](h[:, 1:])[0].numpy()
    W = sae[2].weight.numpy()
    alignment = np.abs(v @ W) * (a > 0)
    i, k = np.unravel_index(alignment.argmax(), alignment.shape)
    rand = rng.normal(size=48)
    rand /= np.linalg.norm(rand)

    def apply(direction):
        x = h.clone()
        x[0, i + 1] -= torch.tensor(a[i, k] * direction, dtype=x.dtype)
        s = second(reader.model, x, m)
        return s, reader.model.head(s).argmax(-1)

    base, t = apply(np.zeros(48))
    y, u = apply(W[:, k])
    z, w = apply(rand)
    return [
        alignment[i, k],
        np.max(np.abs(np.roll(v, 1, axis=0) @ W) * (a > 0)),
        float((y - base).norm()),
        float((z - base).norm()),
        int((u != t).sum()),
        int((w != t).sum()),
    ]


def run():
    torch.set_num_threads(1)
    reader = c.Reader(c.ARCHIVE, "D")
    frame = reader.frame
    h, _ = first(reader, frame.x)
    sae = sparse(h)
    R = frame.x
    G = R @ R.T
    _, x, _, test = c.bank()
    y = unit(x[test].astype(float))
    result = {"classical": control()}
    for mode in ("equal", "empirical"):
        _, g, u = Field(frame, prior=mode).observe(y)
        result[mode] = dict(positive=sum(g > 0), meanCarry=u.mean())
    # Matched sign crossings are chosen on the upstream flow, with no family labels.
    rng = np.random.default_rng(43)
    grid = 2.0 ** np.arange(-1, 8.01, 0.5)
    layers = []
    for i in range(0, 254, 16):
        path = []
        z = y[i]
        for j, s in enumerate(grid):
            w = softmax(s * (R @ z))
            eig, _ = top(R, G, w)
            path.append((z, s * eig - 1))
            if j < len(grid) - 1:
                z = z + (1 - s / grid[j + 1]) * (w @ R - z)
        gains = np.array([r[1] for r in path])
        crossings = np.where((gains[:-1] <= 0) & (gains[1:] > 0))[0]
        idx = int(crossings[0] + 1) if len(crossings) else int(abs(gains).argmin())

        def read(j):
            h, m = first(reader, unit(path[j][0])[None])
            J = jac(reader.model, h, m)
            gain, leak = modes(J)
            return dict(
                step=j,
                localGrowth=gains[j],
                fourierGain=gain,
                leakage=leak,
                patch=intervene(reader, h, m, sae, J, rng),
            )

        trajectory = np.stack([z for z, g in path])
        energy = (dct(trajectory - trajectory.mean(0), axis=0, norm="ortho") ** 2).sum(
            1
        )
        layers.append(
            dict(
                index=i,
                crossed=bool(len(crossings)),
                near=read(idx),
                control=read((idx + len(grid) // 2) % len(grid)),
                lowFrequency=energy[1:4].sum() / energy.sum(),
            )
        )
    result["traces"] = layers
    save("modes.json", result)


if __name__ == "__main__":
    run()
