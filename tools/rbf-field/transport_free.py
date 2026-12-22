"""Open text transfer on 404 reference and 254 evaluation definitions."""

from pathlib import Path
import sys, lzma
import numpy as np
import torch
from scipy.special import softmax
from transport_data import ROOT, data, r, load
from transport import Field, face
import condition as c

torch.set_num_threads(1)


def bank():
    rows, x, ref, field = c.bank()
    return c.unit(x[field])


@torch.inference_mode()
def axes(reader):
    f = reader.frame
    sites = []
    handles = [
        layer.norm2.register_forward_hook(
            lambda m, args, h: sites.append(h[:, -4:].numpy().astype(float))
        )
        for layer in reader.model.layers
    ]
    try:
        reader.model(
            f.encode(f.x, True), torch.ones((len(f.x), 1), dtype=torch.long), tail=True
        )
    finally:
        for h in handles:
            h.remove()
    result = []
    for site in sites:
        # Equal family weight. Five contrasts per masked position.
        centers = np.einsum("nc,nbd->bcd", f.hot / f.hot.sum(0), site)
        delta = centers - centers.mean(1, keepdims=True)
        U = np.linalg.svd(delta, full_matrices=False)[2][:, :5]
        result.append((centers, U.transpose(0, 2, 1) @ U))
    return result


@torch.inference_mode()
def generate(reader, x, aux, particles, weight):
    """Only masked positions change. The clean prefix and all other axes pass through."""
    z = reader.frame.encode(x, True)
    m = reader.model
    seq = torch.ones((len(x), 1), dtype=torch.long)
    active = np.arange(len(x))
    result = [None] * len(x)
    for _ in range(c.LIMIT // 4):

        def override(centers, proj):
            def patch(_, args, h):
                old = h[:, -4:].numpy().astype(float)
                goal = np.einsum("nc,bcd->nbd", particles[active], centers)
                shift = np.einsum("nbd,bde->nbe", goal - old, proj)
                u = h.clone()
                u[:, -4:] = torch.tensor(
                    old + weight[active, None, None] * shift, dtype=h.dtype
                )
                return u

            return patch

        handles = [
            layer.norm2.register_forward_hook(override(*info))
            for layer, info in zip(m.layers, aux, strict=True)
        ]
        try:
            pred = m(z[active], seq, tail=True)[0]
        finally:
            for h in handles:
                h.remove()
        seq = c.candidates(pred, seq, 1)[:, 0]
        ended = (seq.eq(2).any(1) | (seq.size(1) - 1 >= c.LIMIT)).numpy()
        for j, tokens in zip(active[ended], seq[ended, 1:].tolist()):
            if 2 in tokens:
                tokens = tokens[: tokens.index(2)]
            result[j] = c.decoder.re.sub(
                r"\s+([,.;:!?])", r"\1", " ".join(reader.frame.vocab[i] for i in tokens)
            )
        seq = seq[~ended]
        active = active[~ended]
        if not len(active):
            break
    return result


def prepare(dest):
    reader = c.Reader(c.ARCHIVE, "D")
    f = reader.frame
    x = bank()
    p, g, carry = Field(f).observe(x)
    aux = axes(reader)
    modes = dict(patch=1 - carry, constant=np.full(len(x), 0.75))
    result = {}
    for name, w in modes.items():
        result[name] = [
            t
            for i in range(0, len(x), 32)
            for t in generate(reader, x[i : i + 32], aux, p[i : i + 32], w[i : i + 32])
        ]
    check = generate(reader, x[:16], aux, p[:16], np.zeros(16))
    assert check == data.read(c.ARCHIVE / "D.json")["direct"]["field"][:16]
    result.update(growth=g.round(8).tolist(), carry=carry.round(8).tolist())
    data.save(ROOT / "generated.json", result)
    seq = list(dict.fromkeys(result["patch"] + result["constant"]))
    data.save(dest / "open.json", seq)
    print(len(seq), "unique outputs")


def archived(arm):
    j = data.read(c.ARCHIVE / (arm + ".json"))
    seq = list(
        dict.fromkeys(
            s
            for mode in ["direct", "profile"]
            for k in ["field", "q15", "q16"]
            for s in j[mode][k]
        )
    )
    x = c.unit(
        np.frombuffer(
            lzma.decompress((c.ARCHIVE / (arm + ".f32.xz")).read_bytes()), "<f4"
        ).reshape(-1, 1024)
    )
    return j["direct"]["field"], dict(zip(seq, x, strict=True))


def choices():
    extra = data.read(ROOT / "generated.json")
    seq = list(dict.fromkeys(extra["patch"] + extra["constant"]))
    table = load("open", seq)
    return {
        **{k: archived(k) for k in ("D", "E")},
        **{k: (extra[k], table) for k in ["patch", "constant"]},
    }


def measures(frame, field, x):
    y = field.T(x)
    p = field.weights(x)[1]
    *_, sign, walsh = frame.features(x, y)
    return p, sign, walsh


def similarity(a, b):
    return (r.unit(a) * r.unit(b)).sum(1)


def predict(dest):
    fs = c.Frame()
    f = Field(fs)
    x = bank()
    p, s, b = measures(fs, f, x)
    gen = choices()
    arms = ["E", "D", "patch"]
    parts = []
    for k in arms:
        texts, table = gen[k]
        Y = np.stack([table[t] for t in texts])
        q, t, v = measures(fs, f, Y)
        parts.append(
            np.stack(
                [
                    similarity(x, Y),
                    np.sqrt(p * q).sum(1),
                    similarity(s, t),
                    similarity(b, v),
                ],
                axis=1,
            )
        )
    a = np.stack(parts, axis=1)
    weights = np.array([0.5, 0.3, 0.15, 0.05])
    picks = {}
    for k, w in [
        ("selected", weights),
        ("cosine", [1.0, 0.0, 0.0, 0.0]),
        ("noSpectrum", [0.5, 0.3, 0, 0]),
        ("noMass", [0.5, 0, 0.15, 0.05]),
    ]:
        picks[k] = [arms[i] for i in (a @ w).argmax(1)]
    picks["noWrite"] = [arms[i] for i in (a[:, :2] @ weights).argmax(1)]
    text = [gen[k][0][i] for i, k in enumerate(picks["selected"])]
    data.save(
        ROOT / "open-decisions.json",
        dict(arms=arms, measures=a.round(7).tolist(), routes=picks, selected=text),
    )
    data.save(dest / "echo.json", list(dict.fromkeys(text)))


if __name__ == "__main__":
    dict(prepare=prepare, predict=predict)[sys.argv[1]](Path(sys.argv[2]))
