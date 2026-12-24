"""Independent CPU tensor construction by factorial differencing, no NumPy design matrix."""

import sys
from pathlib import Path

import numpy as np
import torch
from q48_torch import readers, tensor, verify_plan
from q50_freeze import EPS, LOCK, MODEL, N, inputs, load, reference


def spectrum(rows):
    # Split the last factorial index first. Bit order low to high is P, V, Y, [F].
    h = rows.clone()
    n = h.shape[-2]
    step = 1
    while step < n:
        z = h.reshape(*rows.shape[:-2], -1, 2, step, h.shape[-1])
        a, b = z.unbind(-3)
        h = torch.stack([(a + b) / 2, (a - b) / 2], -3).reshape_as(rows)
        step *= 2
    idx = [4, 1, 5, 2, 6, 3, 7]
    if n == 16:
        idx.extend([8, 12, 9, 13, 10, 14, 11, 15])
    return h[..., idx, :]


def compute(x, k, r):
    event = (x @ k.flatten(0, 2).T).reshape(len(x), -1, 4).amax(2).argmax(1)
    bank = r[event]
    sim = (bank @ x[:, None, :, None]).squeeze(-1)
    route = (120 * sim.amax(-1)).softmax(1)
    nn = sim.reshape(len(x), 2, 2, 4).amax(3)
    gap = nn[:, :, 0] - nn[:, :, 1]
    axes = spectrum(r)[event]
    norms = axes.norm(dim=-1)
    s = (axes @ (x[:, None, :] - bank.mean(2)).unsqueeze(-1)).squeeze(-1)
    u = s / norms.clamp_min(EPS)
    size = s.norm(dim=-1, keepdim=True)
    a, b = s[:, :, 1::2], s[:, :, 2::2]
    energy = a.square() + b.square()
    share = energy / size.square()
    v = 2 * a * b / energy
    balance = (a.square() - b.square()) / energy
    d = 2 * a * b / size.square()
    gate = torch.cat(
        [
            torch.ones_like(size),
            torch.eye(2, dtype=x.dtype).expand(len(x), 2, 2),
            u[:, :, 1:3].abs(),
            size,
            u[:, :, 3:4].abs(),
            share,
            v.abs(),
            balance.abs(),
            norms[:, :, 1:3],
        ],
        2,
    )

    def mix(z):
        return (z * route[:, :, None]).sum(1)

    def gated(z):
        return mix((z.unsqueeze(-1) * gate.unsqueeze(-2)).flatten(2))

    g = gated(d)
    s4 = spectrum(r.flatten(1, 2))[event]
    t = (s4 @ (x - bank.mean((1, 2))).unsqueeze(-1)).squeeze(-1)
    seven = 2 * t[:, 1::2] * t[:, 2::2] / t.square().sum(1, keepdim=True)
    direct = gated(u[:, :, :1])
    f = {
        "fixed": mix(d),
        "gated": g,
        "raw": gated(2 * a * b),
        "nearestFit": gated(gap.unsqueeze(-1)),
        "direct": direct,
        "hybrid": torch.cat([g, direct], 1),
        "seven": seven,
    }
    for j, key in enumerate(("noOrder", "noVoice", "noMixed")):
        f[key] = gated(d[:, :, [i for i in range(3) if i != j]])
    out = {key: z @ tensor(MODEL["weights"][key]) for key, z in f.items()}
    out.update(zip(("product", "voice", "mixed"), mix(d).T))
    out["nearest"] = nn[:, :, 0].amax(1) - nn[:, :, 1].amax(1)
    out["equal"] = mix(d).sum(1)
    out["routedNearest"] = mix(gap.unsqueeze(-1)).ravel()
    return event, out


def check(ref, x, k, r, v, plan, i):
    x, k, r = map(tensor, (x, k, r))
    ev, out = compute(x, k, r)
    err = 0.0
    for key, y in out.items():
        y0 = tensor(v["m_" + key])
        err = max(err, (y - y0).abs().max().item())
        torch.testing.assert_close(y, y0, atol=1e-9, rtol=0)
        assert torch.equal(
            torch.where(y.abs() > EPS, 2 * ev + (y < 0), -1), torch.as_tensor(v[key])
        )
    x = x[:100]
    k = k.flatten(1, 2)
    s, raw = readers(ref, LOCK, x, k)
    plan = dict(plan, queues=plan["queues"].copy())
    order = plan["queues"].pop("transport")
    verify_plan(s, raw, k, LOCK, plan, 500000 + i)
    top = s["native"].argmax(1)

    def logistic(a, key):
        w = tensor(LOCK[key])
        return (a @ w[1:] + w[0]).sigmoid()

    def gap(name):
        a, b = s[name].topk(2).values.T
        return a - b

    z = raw.flatten(1)
    feats = [gap(key) for key in ("native", "phase", "nearest", "signed")] + [
        z.amax(1),
        (32 * z).softmax(1).square().sum(1),
        top == s["nearest"].argmax(1),
        top == s["signed"].argmax(1),
    ]
    keys = k.reshape(-1, 2, 1024)
    gram = (keys.flatten(0, 1) @ keys.flatten(0, 1).T).reshape(10, 2, 10, 2)
    a = torch.arange(10)
    same = gram[a, 0, a, 1]
    rev = 1 - gram[a, :, a ^ 1, :].diagonal(dim1=1, dim2=2)
    gram[a, :, a, :] = -torch.inf
    passive = logistic(torch.cat([same[:, None], rev, gram.amax((2, 3))], 1), "passive")
    margin = out[MODEL["candidate"]][:100]
    t = torch.where(margin.abs() > EPS, 2 * ev[:100] + (margin < 0), -1)
    assert t.tolist() == plan["candidate"]
    cost = logistic(torch.stack(feats, 1), "yes") * passive[t] * margin.abs().sigmoid()
    cost[t < 0] = -1
    torch.testing.assert_close(cost, tensor(plan["transportValue"]), atol=1e-9, rtol=0)
    assert order == cost.argsort(descending=True, stable=True)[:50].tolist()
    return err, len(out)


@torch.inference_mode()
def verify(root):
    torch.set_num_threads(1)
    v = dict(np.load(root / "votes.npz"))
    ref = reference(root)
    errs = []
    for i, plan in enumerate(load(root / "queues.json")):
        a = {key.split("_", 1)[1]: z for key, z in v.items() if key.startswith(str(i) + "_")}
        err, n = check(ref, *inputs(root, i)[:3], a, plan, i)
        errs.append(err)
    assert len(errs) == N
    return {
        "torch": str(torch.__version__),
        "arms": n,
        "rows": N * 270,
        "queues": N * 5,
        "maxAbs": max(errs),
    }


if __name__ == "__main__":
    print(verify(Path(sys.argv[1])))
