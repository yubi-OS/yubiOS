"""Verify archived Q49 pre-join decisions through a second CPU tensor implementation."""

import sys
from pathlib import Path

import numpy as np
import torch
from q48_model import load, reference
from q48_torch import readers, tensor, verify_plan
from q49_data import TEST
from q49_freeze import isolated
from q49_model import EPS, LOCK, test_inputs


@torch.inference_mode()
def verify(root):
    ref = reference(root)
    A = dict(np.load(root / "maps.npz"))
    w = {n: tensor(v) for n, v in A.items()}
    plans = load(root / "queues.json")
    votes = dict(np.load(root / "votes.npz"))
    errors = []

    def check(a, b):
        err = float((a - tensor(b)).abs().max())
        assert err < 1e-8, err
        errors.append(err)

    for i in TEST:
        x, b, m, k, *_ = test_inputs(root, i)
        keys = tensor(k).view(5, 2, 2, -1)
        for tag, X in [("a", x), ("b", b), ("m", m)]:
            z = tensor(X)
            base, r = readers(ref, LOCK, z, tensor(k))
            prefix = str(i) + tag + "_"
            _, margins, _, npbase, _ = isolated(ref, A, X, k)
            for n, a in base.items():
                check(a, npbase[n])
                assert np.array_equal(a.argmax(1).numpy(), votes[prefix + n])
            g = (6 * z @ w["W"]).softmax(1)
            check(g, votes[prefix + "grammar"])
            ev = base["nearest"].argmax(1) // 2
            nearest = keys[ev]
            delta = z - nearest.mean((1, 2))
            t = (nearest[:, 0] - nearest[:, 1]).mean(1) / 2
            q = torch.nn.functional.normalize(t)
            l, rmap = w["full_L"], w["full_R"]
            pred = delta + torch.einsum("bd,gdk,bg,gkj->bj", delta, l, g, rmap)
            dot = (pred * q).sum(1)
            cos = torch.nn.functional.cosine_similarity(pred, q)
            score = torch.stack([cos, dot], 1) @ w["full_w"]
            a0, a1, b0, b1 = (nearest.flatten(1, 2) * z[:, None]).sum(2).unbind(1)
            odd = torch.stack(
                [
                    a0 - b0,
                    a1 - b1,
                    torch.maximum(a0, a1) - torch.maximum(b0, b1),
                    (a0 - b0) * (a0 + b0 - a1 - b1),
                    (a1 - b1) * (a0 + b0 - a1 - b1),
                    cos,
                    dot,
                ],
                1,
            )
            offset = ((odd @ w["full_coef"].view(4, 7).T) * g).sum(1)
            s = torch.where(
                (cos.abs() > EPS) & (t.norm(dim=1) > EPS) & (pred.norm(dim=1) > EPS),
                score - offset,
                0.0,
            )
            check(s, votes[prefix + "margin_full"])
            check(s, margins["full"])
            idx = torch.where(s.abs() > EPS, 2 * ev + (s < 0), -1)
            assert idx.tolist() == votes[prefix + "full"].tolist()
            if tag == "a":
                plan = plans[i]
                legacy = {
                    **plan,
                    "queues": {n: q for n, q in plan["queues"].items() if n != "transport"},
                }
                verify_plan(base, r, tensor(k), LOCK, legacy, 490000 + i)
                coeff = tensor(LOCK["passive"])
                kk = keys.reshape(10, 2, -1)
                u = torch.arange(10)
                sim = (kk.flatten(0, 1) @ kk.flatten(0, 1).T).view(10, 2, 10, 2)
                sim[u, :, u, :] = -torch.inf
                f = torch.cat(
                    [
                        (kk[:, 0] * kk[:, 1]).sum(1, keepdim=True),
                        1 - (kk * kk[u ^ 1]).sum(2),
                        sim.amax((2, 3)),
                    ],
                    1,
                )
                prob = (f @ coeff[1:] + coeff[0]).sigmoid()
                v = tensor(plan["expected"]) / prob[base["native"].argmax(1)]
                v *= prob[idx] * (1 + s.abs().tanh()) / 2
                v[idx < 0] = -1
                check(v, plan["transportValue"])
                assert (
                    v.argsort(descending=True, stable=True)[:50].tolist()
                    == plan["queues"]["transport"]
                )
    return {
        "torch": torch.__version__,
        "maxAbs": max(errors),
        "arrays": len(errors),
        "calls": len(TEST) * 208,
        "queues": len(TEST) * 5,
    }


if __name__ == "__main__":
    print(verify(Path(sys.argv[1])))
