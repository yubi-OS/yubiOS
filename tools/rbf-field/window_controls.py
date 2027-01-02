"""Sparse onset and fixed-site nulls in D, and a separate trained token diffusion control."""

import json, sys
from pathlib import Path
import numpy as np
import torch
from torch import nn
from scipy.special import softmax
from integration_data import c, get, unit
from critical_modes import first, second, jac, sparse, modes
from ordered_reader import output
from vector_codec import transform, rotations, grid
from scipy.fft import dct


def causal():
    reader = c.Reader(c.ARCHIVE, "D")
    R = reader.frame.x
    h, _ = first(reader, R)
    sae = sparse(h)
    _, x, _, te = c.bank()
    rng = np.random.default_rng(344)
    results = []
    for trace in get("integration/modes.json")["traces"]:
        y = c.unit(x[[te[trace["index"]]]])[0]
        path = []
        for s in 2.0 ** np.arange(-1, 8.01, 0.5):
            path.append(unit(y))
            y = y + (1 - 2**-0.5) * (softmax(s * (R @ y)) @ R - y)
        h, m = first(reader, np.stack(path))
        act = sae[:2](h[:, 1:]).detach().numpy()
        W = sae[2].weight.detach().numpy()

        def at(j):
            f = h[j : j + 1]
            mem = m[j : j + 1]
            J = jac(reader.model, f, mem)
            v = np.linalg.svd(J, full_matrices=False)[2][0].reshape(4, 48)
            i, k = np.unravel_index(np.argmax(abs(v @ W) * (act[j] > 0)), (4, 96))
            draw = rng.normal(size=(32, 48))
            draw = unit(draw)
            a = np.vstack([np.zeros(48), W[:, k], draw])
            p = f.repeat(len(a), 1, 1)
            p[:, 1 + i] -= torch.tensor(a * act[j, i, k], dtype=f.dtype)
            z = second(reader.model, p, mem.expand(len(p), -1, -1))
            labels = reader.model.head(z).argmax(-1)
            flips = (labels != labels[0]).sum(1)
            p[1, 1 + i] += torch.tensor(a[1] * act[j, i, k], dtype=f.dtype)
            restored = second(reader.model, p[1:2], mem)
            torch.testing.assert_close(
                restored, second(reader.model, f, mem), rtol=5e-5, atol=5e-5
            )
            u = abs(v @ W[:, k])
            return dict(
                feature=int(k),
                site=int(i),
                aligned=float(u[i]),
                fixedRoll=float(np.delete(u, i).mean()),
                onset=int(np.flatnonzero(act[:, i, k] > 0)[0]),
                step=j,
                flips=int(flips[1]),
                null=float(flips[2:].float().mean()),
            )

        results.append([at(trace[t]["step"]) for t in ["near", "control"]])
    # Integer DCT across the two actual blocks. Compare a randomized second-layer pairing.
    a, m = first(reader, c.unit(x[te]))
    b = second(reader.model, a, m)

    def energy(v):
        q = grid(np.stack([a[:, 1:].numpy(), v.numpy()], -1).reshape(-1, 2) / 16, 16)
        ops = rotations(dct(np.eye(2), axis=1, norm="ortho"), 0)
        coeff = transform(q, ops)
        assert np.array_equal(transform(coeff, ops, True), q)
        return float(np.square(coeff[:, 0]).sum() / np.square(coeff).sum())

    return dict(
        rows=results, layerDC=energy(b), shuffledDC=energy(b[rng.permutation(len(b))])
    )


class Denoiser(nn.Module):
    """One-dimensional U-Net. A skip path and a half-resolution path share no weights."""

    def __init__(self):
        super().__init__()
        conv = lambda a, b: nn.Conv1d(a, b, 3, padding=1, padding_mode="circular")
        self.pre = nn.Sequential(conv(9, 24), nn.SiLU(), conv(24, 24), nn.SiLU())
        self.deep = nn.Sequential(
            nn.AvgPool1d(2),
            conv(24, 32),
            nn.SiLU(),
            conv(32, 24),
            nn.Upsample(scale_factor=2),
        )
        self.post = nn.Sequential(conv(48, 24), nn.SiLU(), conv(24, 8))

    def forward(self, x, t):
        h = self.pre(torch.cat([x, t.expand(len(x), 1, x.shape[-1])], 1))
        return self.post(torch.cat([h, self.deep(h)], 1))


def probe(w):
    from transformers import AutoTokenizer
    from safetensors import safe_open

    torch.manual_seed(342)
    tok = AutoTokenizer.from_pretrained(w / "flan", local_files_only=True)
    raw = sum(
        [json.loads(f.read_text()) for f in sorted((w / "glosses").glob("*.txt"))[:10]],
        [],
    )
    ids = torch.tensor(
        [a[:16] for a in tok(raw, add_special_tokens=False).input_ids if len(a) >= 16]
    )
    with safe_open(w / "flan/model.safetensors", framework="pt") as f:
        E = f.get_tensor("shared.weight")
    z = E[ids] @ torch.randn(E.shape[1], 8)
    z = z.permute(0, 2, 1)
    train = z[:-256]
    test = z[-256:]
    mean = train.mean((0, 2), keepdim=True)
    std = train.std((0, 2), keepdim=True)
    train = (train - mean) / std
    test = (test - mean) / std

    def dct_share(x):
        q = grid((x.numpy().reshape(-1, 16) / 32), 16)
        ops = rotations(dct(np.eye(16), axis=1, norm="ortho"), 0)
        c = transform(q, ops)
        assert np.array_equal(q, transform(c, ops, True))
        return float((c[:, 1:4] ** 2).sum() / (c[:, 1:] ** 2).sum())

    net = Denoiser()
    opt = torch.optim.AdamW(net.parameters(), lr=0.003)
    for j in range(600):
        x = train[torch.randint(len(train), (64,))]
        s = 0.01 + 0.98 * torch.rand(len(x), 1, 1)
        y = x * torch.sqrt(1 - s**2) + s * torch.randn_like(x)
        loss = (net(y, s) - x).square().mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    results = {}
    for boundary in ["circular", "zeros"]:
        for mod in net.modules():
            if isinstance(mod, nn.Conv1d):
                mod.padding_mode = boundary
        values = []
        for t in [0.95, 0.8, 0.6, 0.4, 0.2, 0.05]:
            s = torch.tensor([[[t]]])

            def drift(a):
                d = a.reshape(16, 8).T[None]
                return (net(d, s) - d)[0].T.flatten()

            J = torch.autograd.functional.jacobian(
                drift, torch.zeros(128), vectorize=True
            ).numpy()
            F = np.kron(np.fft.fft(np.eye(16), norm="ortho"), np.eye(8))
            A = (F @ J @ F.conj().T).reshape(16, 8, 16, 8)
            B = np.stack([A[k, :, k] for k in range(16)])
            growth = np.linalg.eigvals(B).real.max(1)
            leak = 1 - (abs(B) ** 2).sum() / (abs(A) ** 2).sum()
            # Trace of the position-to-position block response. This is not a reaction matrix.
            local = J.reshape(16, 8, 16, 8)[8].trace(axis1=0, axis2=2) / 8
            with torch.no_grad():
                y = test * np.sqrt(1 - t * t) + t * torch.randn_like(test)
                h = net(y, s)
                u = h - h.mean(0)
                corr = [
                    float((u * u.roll(k, 2)).mean() / u.square().mean())
                    for k in range(1, 9)
                ]
                values.append(
                    dict(
                        sigma=t,
                        loss=float((h - test).square().mean()),
                        inputLoss=float((y - test).square().mean()),
                        growth=growth[:9].tolist(),
                        leak=float(leak),
                        trace=local.tolist(),
                        correlations=corr,
                        shiftError=float(
                            (net(y.roll(1, 2), s) - h.roll(1, 2)).square().mean()
                        ),
                    )
                )
        results[boundary] = values
    return dict(
        n=len(train),
        nTest=len(test),
        ordered=dct_share(test),
        permuted=dct_share(test[:, :, torch.randperm(16)]),
        spectra=results,
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    output(
        Path(sys.argv[2]), dict(decoder=causal(), tokenModel=probe(Path(sys.argv[1])))
    )
