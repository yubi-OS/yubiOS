"""Q54 direct BGE-M3 -> text probe, without retrieval or a sentence bank.

Train and evaluate with python q54_decoder.py work53 work54.
Use decode("work54/decoder.npz", raw_vectors) with NumPy and CPU PyTorch.
Training is SICK-specific. Decoding is lossy and may invent or omit facts.
"""

import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

SEED, EPOCHS, BATCH, HIDDEN, LIMIT = 5401, 20, 96, 96, 40
RIDGE, LR = 0.5, 0.003
PAD, BOS, EOS = 0, 1, 2


def tokens(s):
    return re.findall(r"\w+(?:[-']\w+)*|[^\w\s]", s.casefold())


def split(panels):
    def sentences(key):
        return {s for row in panels[key] for s in row[1:3]}

    train = sentences("train")
    exclude = train | sentences("trial")
    test = sorted(
        sentences("sick") - exclude, key=lambda s: hashlib.sha256(s.encode()).digest()
    )
    if {tuple(tokens(s)) for s in exclude} & {tuple(tokens(s)) for s in test}:
        raise ValueError("normalized split overlap")
    return sorted(train), test


def unit(raw):
    x = np.asarray(raw, dtype=np.float64)
    if x.ndim == 1:
        x = x[None, :]
    if x.ndim != 2 or x.shape[1] != 1024 or not len(x):
        raise ValueError("expected one or more 1024-dimensional BGE-M3 vectors")
    norm = np.linalg.norm(x, axis=1, keepdims=True)
    if not np.isfinite(norm).all() or (norm < 1e-8).any():
        raise ValueError("invalid vector")
    return x / norm


def lexical_fit(z, y):
    """Ridge regression on centered features with an unpenalized intercept.

    For training the GRU, subtract each sentence's self-influence analytically.
    Return word-presence estimates relative to the corresponding training mean.
    """
    n, d = z.shape
    residual = y - y.mean(0)
    influence = np.linalg.solve(z.T @ z + RIDGE * np.eye(d), z.T)
    weights = influence @ residual
    h = (z * influence.T).sum(1, keepdims=True) + 1 / n
    # Leave-one-out prediction minus the leave-one-out word frequency.
    loo = (z @ weights - h * residual) / (1 - h) + residual / (n - 1)
    return weights, loo


class Generator(nn.Module):
    def __init__(self, size):
        super().__init__()
        self.prefix = nn.Linear(1024, HIDDEN)
        self.words = nn.Embedding(size, HIDDEN, padding_idx=PAD)
        nn.init.normal_(self.words.weight, std=0.1)
        self.gru = nn.GRU(2 * HIDDEN, HIDDEN, batch_first=True)
        self.norm = nn.LayerNorm(HIDDEN)
        self.bias = nn.Parameter(torch.zeros(size))

    def context(self, z, evidence):
        return torch.tanh(self.prefix(z * 40)), 3.5 * torch.asinh(
            8 * evidence.clamp(0, 1)
        )

    def forward(self, prev, ctx, state):
        words = self.words(prev)
        return self.gru(torch.cat((words, ctx[:, None].expand_as(words)), -1), state)

    def logits(self, hidden, prior):
        return F.linear(self.norm(hidden), self.words.weight, self.bias) + prior


def fit(train, raw, path):
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    rows = [tokens(s) for s in train]
    vocab = ["<pad>", "<bos>", "<eos>"] + sorted({w for row in rows for w in row})
    ids = {w: i for i, w in enumerate(vocab)}
    seq = nn.utils.rnn.pad_sequence(
        [torch.tensor([BOS, *(ids[w] for w in row), EOS]) for row in rows],
        batch_first=True,
        padding_value=PAD,
    )
    x = unit(raw)
    mean = x.mean(0)
    y = np.zeros((len(x), len(vocab)))
    y[np.arange(len(x))[:, None], seq.numpy()] = 1
    y[:, :3] = 0
    weights, loo = lexical_fit(x - mean, y)
    z, prior = torch.FloatTensor(x - mean), torch.FloatTensor(loo)
    model = Generator(len(vocab))
    opt = torch.optim.AdamW(model.parameters(), lr=LR)
    for epoch in range(EPOCHS):
        total = 0
        for ix in torch.randperm(len(seq)).split(BATCH):
            a = seq[ix]
            stop = int((a != PAD).sum(1).max())
            targets = a[:, 1:stop]
            valid = targets != PAD
            ctx, evidence = model.context(z[ix], prior[ix])
            out, _ = model(a[:, : stop - 1], ctx, ctx[None])
            scores = model.logits(out[valid], evidence[valid.nonzero()[:, 0]])
            loss = F.cross_entropy(scores, targets[valid])
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            total += float(loss.detach()) * int(valid.sum())
        print(
            f"epoch {epoch + 1} mean NLL {total / int((seq[:, 1:] != PAD).sum()):.5f}",
            flush=True,
        )
    np.savez(
        path,
        vocabulary=vocab,
        mean=mean,
        lexical=weights.astype(np.float32),
        **{k: v.numpy() for k, v in model.state_dict().items()},
    )


@torch.inference_mode()
def decode(path, raw):
    """Greedily generate a list of strings from one vector or an N x 1024 matrix."""
    x = unit(raw)
    with np.load(path, allow_pickle=False) as checkpoint:
        vocab = checkpoint["vocabulary"].tolist()
        model = Generator(len(vocab)).eval()
        model.load_state_dict(
            {k: torch.from_numpy(checkpoint[k]) for k in model.state_dict()}
        )
        z = torch.FloatTensor(x - checkpoint["mean"])
        weights = torch.from_numpy(checkpoint["lexical"])
    results = []
    for batch in z.split(BATCH):
        ctx, prior = model.context(batch, batch @ weights)
        state = ctx[None]
        prev = torch.full((len(batch), 1), BOS)
        done = torch.zeros(len(batch), dtype=torch.bool)
        seq = []
        for i in range(LIMIT):
            out, state = model(prev, ctx, state)
            scores = model.logits(out[:, 0], prior)
            scores[:, : EOS + int(i == 0)] = -torch.inf
            prev = scores.argmax(1, keepdim=True)
            seq.append(prev)
            done |= prev[:, 0] == EOS
            if done.all():
                break
        for row in torch.cat(seq, 1).tolist():
            words = [vocab[j] for j in row[: row.index(EOS) if EOS in row else LIMIT]]
            s = re.sub(r"\s+([,.:;!?])", r"\1", " ".join(words))
            results.append(s[:1].upper() + s[1:])
    return results


def metrics(sources, generated, train):
    exact = normalized = repeats = in_train = capped = 0
    f1 = []
    for s, g in zip(sources, generated, strict=True):
        a, b = tokens(s), tokens(g)
        exact += s == g
        normalized += a == b
        in_train += g in train
        grams = list(zip(b, b[1:], b[2:]))
        repeats += len(set(grams)) < len(grams)
        capped += len(b) >= LIMIT
        f1.append(2 * sum((Counter(a) & Counter(b)).values()) / (len(a) + len(b)))
    return {
        "exact": exact,
        "normalized": normalized,
        "mean_token_f1": float(np.mean(f1)),
        "repeated_trigram": repeats,
        "at_limit": capped,
        "seen_in_train": in_train,
        "distinct": len(set(generated)),
    }


def run(root, out):
    from q53_data import D, load, rows, save, sha, vectors

    torch.set_num_threads(1)
    train, test = split(rows(root))
    vec = vectors(root, "s")
    files = load(D / "seal.json")["files"]
    for key in load(D / "inventory.json")["batches"]:
        if key.startswith("s"):
            name = key + ".f32"
            if files[name] != sha(root / name):
                raise ValueError(name)
    plan = out / "decoder-plan.json"
    checkpoint = out / "decoder.npz"
    records = out / "decoder-rows.json"
    free = out / "free.json"
    save(
        plan,
        {
            "code_sha256": sha(__file__),
            "data_code_sha256": sha(Path(__file__).with_name("q53_data.py")),
            "inventory_sha256": sha(D / "inventory.json"),
            "seal_sha256": sha(D / "seal.json"),
            "torch": torch.__version__,
            "numpy": np.__version__,
            "cpu_threads": 1,
            "train": "SICK unique TRAIN sentences only",
            "n_train": len(train),
            "test": "SICK unique TEST minus TRAIN and TRIAL, exact UTF-8 SHA256 ascending",
            "n_test": len(test),
            "train_sha256": hashlib.sha256("\n".join(train).encode()).hexdigest(),
            "test_sha256": hashlib.sha256("\n".join(test).encode()).hexdigest(),
            "seed": SEED,
            "epochs": EPOCHS,
            "batch": BATCH,
            "hidden": HIDDEN,
            "limit": LIMIT,
            "ridge": RIDGE,
            "lr": LR,
            "control": "rotate conditioning vectors forward by one row",
            "reembed": "first 128 generated strings, retaining duplicates",
            "metrics": [
                "exact",
                "casefolded token equality",
                "macro multiset token F1",
                "repeated trigram",
                "at token limit",
                "seen in train",
                "distinct",
            ],
        },
    )
    fit(train, np.stack([vec[s] for s in train]), checkpoint)
    x = np.stack([vec[s] for s in test])
    decoded = decode(checkpoint, x)
    permuted = decode(checkpoint, np.roll(x, 1, axis=0))
    if permuted != decoded[-1:] + decoded[:-1]:
        raise ValueError("greedy generation changed across batches")
    save(
        records,
        [
            {"source": s, "decoded": g, "permuted": p}
            for s, g, p in zip(test, decoded, permuted, strict=True)
        ],
    )
    save(free, decoded[:128])
    vocab = {w for s in train for w in tokens(s)}
    summary = {
        "n_train": len(train),
        "n_test": len(test),
        "vocab": len(vocab),
        "sources_with_oov": sum(any(w not in vocab for w in tokens(s)) for s in test),
        "direct": metrics(test, decoded, set(train)),
        "permuted": metrics(test, permuted, set(train)),
        "files": {f.name: sha(f) for f in (plan, checkpoint, records, free)},
    }
    save(out / "decoder-results.json", summary)
    print(summary)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
