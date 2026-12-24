"""Independent CPU tensor check of the frozen Q48 readers and purchase decisions."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import torch

from q48_data import D, TEST
from q48_model import READERS, inputs, load, matrix, reference, scores
from q48_replay import extract


def tensor(x):
    return torch.as_tensor(x, dtype=torch.float64, device="cpu")


def channels(gram):
    """Three depths. Compute the signed coefficients directly from the quartet."""
    levels = []
    for power in (1, 2, 4):
        a, b, c, d = gram.pow(power).reshape(len(gram), -1, 4).unbind(-1)
        mean = (a + b + c + d) / 4
        role = (a + b - c - d) / 4
        voice = (a - b + c - d) / 4
        interaction = (a - b - c + d) / 4
        product = voice * interaction / (voice.square() + interaction.square() + 1e-12).sqrt()
        levels.append(torch.stack([mean, role, product], -1))
    return torch.stack(levels, -2)


def readers(ref, lock, x, bank):
    keys = bank.flatten(0, 1)
    pole = tensor(ref.pole)

    def lens(z):
        # Plain dilation suffices for simultaneous reciprocal inner products.
        h = z @ pole[:, None]
        w = ref.Q * (z - h * pole) / (1 + h)
        r2 = w.square().sum(-1, keepdim=True)
        return (2 * w + (1 - r2) * pole) / (1 + r2)

    gram = x @ keys.T
    alt = lens(x) @ lens(keys).T
    raw = gram.reshape(len(x), -1, 2)
    levels = torch.stack([channels(gram), channels(alt)], -3)
    z = (levels - tensor(ref.center)) / tensor(ref.scale)
    out = {}
    for name in ("native", "phase"):
        weighted = (z * tensor(ref.weights[name])).sum((-3, -2))
        mean, role, product = weighted.unbind(-1)
        diff = role + product
        out[name] = torch.stack([mean + diff, mean - diff], -1).flatten(1)
    voice = x @ tensor(lock["centers"]).T
    out["route"] = raw[torch.arange(len(x)), :, voice.argmax(1)]
    out["nearest"] = raw.amax(-1) * 100
    h = x @ pole
    query_scale = 2 * ref.Q / (1 + h + ref.Q**2 * (1 - h))
    # Divide out the common query factor to recover the scalar feature magnitude.
    out["scalar"] = (alt.reshape_as(raw).amax(-1) - 1) / query_scale[:, None]
    a, b = raw.unbind(-1)
    dr, ds = (raw - raw[:, torch.arange(raw.size(1)) ^ 1]).unbind(-1)
    v = (voice[:, 0] - voice[:, 1])[:, None]
    features = torch.stack([a, b, dr, ds, (dr - ds)*v, (dr + ds)*v,
                            out["nearest"], out["native"], out["phase"], out["scalar"]], -1)
    out["signed"] = features @ tensor(lock["weights"])
    return out, raw


def verify_plan(s, raw, bank, lock, plan, seed):
    def logistic(features, name):
        w = tensor(lock[name])
        return torch.sigmoid(features @ w[1:] + w[0])

    def gap(name):
        first, second = s[name].topk(2).values.unbind(1)
        return first - second

    keys = bank.reshape(-1, 2, 1024)
    n = len(keys)
    idx = torch.arange(n)
    same = (keys[:, 0] * keys[:, 1]).sum(1)
    reverse = 1 - (keys * keys[idx ^ 1]).sum(-1)
    competitors = torch.einsum("iad,jbd->iajb", keys, keys)
    competitors[idx, :, idx, :] = -torch.inf
    f = torch.cat([same[:, None], reverse, competitors.amax((2, 3))], dim=1)
    p, a, b = [logistic(f, name) for name in ("passive", "repair", "harm")]
    table = torch.stack([(1 - p) * (1 - a), (1 - p) * a, p * b, p * (1 - b)], 1)
    recorded = tensor(plan["table"])
    torch.testing.assert_close(table, recorded, rtol=0, atol=1e-9)
    assert torch.equal(table[:, 1] - table[:, 2] > .025,
                       recorded[:, 1] - recorded[:, 2] > .025)
    torch.testing.assert_close(f @ tensor(lock["direct"]), tensor(plan["direct"]),
                               rtol=0, atol=1e-9)
    top = s["native"].argmax(1)
    assert top.tolist() == plan["local"]
    margins = [gap(name) for name in ("native", "phase", "nearest", "signed")]
    sim = raw.flatten(1)
    signals = margins + [sim.amax(1), (sim * 32).softmax(1).square().sum(1),
                         top == s["nearest"].argmax(1), top == s["signed"].argmax(1)]
    value = logistic(torch.stack(signals, 1), "yes") * p[top]
    torch.testing.assert_close(value, tensor(plan["expected"]), rtol=0, atol=1e-9)
    ranking = value.argsort(descending=True, stable=True).numpy()
    # Preserve the protocol's random draws exactly.
    rng = np.random.default_rng(seed)
    audit = np.r_[ranking[:40], rng.choice(ranking[40:], 10, replace=False)]
    assert plan["queues"] == {
        "value": ranking[:50].tolist(),
        "audit": audit.tolist(),
        "uniform": rng.permutation(len(top))[:50].tolist(),
        "gap": gap("native").argsort(descending=True, stable=True)[:50].tolist(),
    }


@torch.inference_mode()
def verify(root):
    ref = reference(root)
    lock = load(D / "model.json")
    frozen = load(D / "back.json")
    plans = load(D / "plan.json")["plans"]
    counts = dict.fromkeys(READERS, 0)
    max_error = 0.
    for i, row, plan in zip(TEST, frozen["blocks"], plans, strict=True):
        x, k, _, keys, spare, messages = inputs(root, i)
        for field, vectors, bank in (("pred", x, k), ("original", x, keys),
                                     ("returns", messages, k), ("exact", messages, keys)):
            out, raw = readers(ref, lock, tensor(vectors), tensor(bank))
            expected, _ = scores(ref, vectors, bank, lock)
            for name in READERS:
                reference_score = tensor(expected[name])
                torch.testing.assert_close(out[name], reference_score, atol=1e-9, rtol=0)
                max_error = max(max_error, (out[name] - reference_score).abs().max().item())
                assert out[name].argmax(1).tolist() == row[field][name], (i, field, name)
                counts[name] += len(vectors)
            if field == "pred":
                verify_plan(out, raw, tensor(k), lock, plan, 480000+i)
                assert raw.argmax(1).tolist() == row["voices"]
                assert (raw.amax((1, 2)) >= lock["gate"]).int().tolist() == row["admit"]
                for j in range(len(k)):
                    replaced = tensor(k).clone()
                    replaced[j] = tensor(spare[j])
                    sim = tensor(x) @ replaced.flatten(0, 1).T
                    assert (sim.amax(1) >= lock["gate"]).int().tolist() == row["deleted"][j]
    prose = tensor(matrix(root, "prose")).reshape(-1, 3, 1024)
    sim = prose[:, 0] @ prose[:, 1:].flatten(0, 1).T
    torch.testing.assert_close(sim, tensor(frozen["prose"]), atol=1e-9, rtol=0)
    print(f"PyTorch {torch.__version__} CPU float64. Verified {sum(counts.values())} winners.")
    print(counts, "maximum score error", max_error)
    print(f"Verified {4*len(TEST)} queues, all switch tables, gates and prose scores.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("pud", type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Enable assertions for the replay")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        extract(args.archive, root, args.pud)
        verify(root)
