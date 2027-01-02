"""Q39 continuous conditioning, block reconstruction and offline inference."""

import argparse
from collections import Counter
import hashlib
import io
import lzma
import json
from pathlib import Path
import time
import zipfile

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

import decoder
from decoder import lift, words, SPECIAL, WIDTH, SEED

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
ARCHIVE = ROOT / "conditioning"
LIMIT, BLOCK = 256, 4


def bank():
    with zipfile.ZipFile(ROOT / "width/bge-m3-bank.zip") as z:
        src, raw = z.read("rows.json"), z.read("vectors.f32")
    if (
        hashlib.sha256(raw).hexdigest()
        != "5b7b4f109c2b0cdf7ca75e94f137b83e4b12853d0fd97405baae64ac4f87639d"
        or hashlib.sha256(src).hexdigest()
        != "7b57cc079349fc1d3656b18e63dc2fa9752118b2329bd009f1a1c0c47b32adc2"
    ):
        raise ValueError("Q13 bank or row order changed")
    rows = json.loads(src)
    refs, field = [
        np.array([i for i, r in enumerate(rows) if r["split"] == split])
        for split in ("reference", "field")
    ]
    return rows, np.frombuffer(raw, "<f4").reshape(658, 1024), refs, field


def unit(x):
    x = np.asarray(x, float)
    n = np.linalg.norm(x, axis=1, keepdims=True)
    if x.ndim != 2 or x.shape[1] != 1024 or not np.all(np.isfinite(n) & (n > 0)):
        raise ValueError("need finite nonzero 1024-vectors")
    return x / n


class Frame:
    """All fitted quantities come from the reference split. Rebuild from the pinned bank."""

    def __init__(self, native=False):
        rows, x, ref, _ = bank()
        self.x = unit(x[ref])
        self.docs = [words(rows[i]["text"]) for i in ref]
        self.vocab = SPECIAL + sorted(set(sum(self.docs, [])))
        names = [rows[i]["family"] for i in ref]
        self.topics = sorted(set(names))
        self.labels = np.array([self.topics.index(t) for t in names])
        self.pole = unit(self.x.mean(0, keepdims=True))[0]
        h = self.x @ self.pole
        self.native = native
        self.power = 1.0 if native else np.mean((1 - h) / (1 + h)) ** -0.5
        self.y = self.chart(self.x)
        self.center = self.y.mean(0)
        self.scale = self.y.std(0)
        d = np.maximum(0, 2 - 2 * self.y @ self.y.T)
        self.gamma = 0.5 / np.median(d[np.triu_indices(len(d), 1)])
        keep, near = [0], d[0].copy()
        for _ in range(63):
            keep.append(int(near.argmax()))
            near = np.minimum(near, d[keep[-1]])
        self.land = self.y[keep]
        self.frame_id = hashlib.sha256(self.land.round(10).astype("<f8").tobytes()).hexdigest()
        self.inverse = np.linalg.pinv(self.land).T
        self.hot = np.eye(len(self.topics))[self.labels]
        # Fixed paired coordinates produce antisymmetric log energy ratios.
        self.cut = np.median(self.y[:, :8], axis=0)
        raw = self.features(self.x, self.y)
        self.stats = [(a.mean(0), a.std(0).clip(1e-8)) for a in raw]
        self.dims = [a.shape[1] for a in raw]

    def chart(self, x):
        if np.any(x @ self.pole < -1 + 1e-10):
            raise ValueError("outside chart")
        return x if self.native else lift(x, self.pole, self.power)

    def features(self, x, y):
        k = np.exp(-self.gamma * np.maximum(0, 2 - 2 * y @ self.land.T))
        support = np.exp(-self.gamma * np.maximum(0, 2 - 2 * y @ self.y.T))
        occ = (support @ self.hot) / support.sum(1, keepdims=True)
        signs = np.log2((1e-5 + k[:, :32]) / (1e-5 + k[:, 32:]))
        bits = np.where(y[:, :8] > self.cut, 1.0, -1.0)
        j, l = np.triu_indices(8, 1)
        spectrum = np.column_stack([bits, bits[:, j] * bits[:, l]])
        return [x, y, k, occ, signs, spectrum]

    def from_readings(self, k, multi=False):
        k = np.asarray(k, float)
        if k.ndim != 2 or k.shape[1] != 64 or not np.all(np.isfinite(k) & (k > 0) & (k <= 1)):
            raise ValueError("expected 64 positive Q39 kernel readings per row")
        y = (
            self.center
            + (1 + np.log(k) / (2 * self.gamma) - self.center @ self.land.T) @ self.inverse
        )
        x = unit(y) if self.native else lift(unit(y), self.pole, 1 / self.power)
        return self.pack(x, y, multi)

    def encode(self, x, multi=False, profile=False):
        x = unit(x)
        y = self.chart(x)
        if profile:
            # Minimum-norm estimate from 64 dot products around the reference center.
            y = self.center + ((y - self.center) @ self.land.T) @ self.inverse
            if multi:
                x = unit(y) if self.native else lift(unit(y), self.pole, 1 / self.power)
        return self.pack(x, y, multi)

    def pack(self, x, y, multi):
        if not multi:
            return torch.tensor((y - self.center) / self.scale, dtype=torch.float32)
        parts = [(a - m) / s for a, (m, s) in zip(self.features(x, y), self.stats)]
        return torch.tensor(np.column_stack(parts), dtype=torch.float32)


class Persistent(nn.Module):
    def __init__(self, frame, arm):
        super().__init__()
        self.block = arm == "D"
        self.multi = arm != "B"
        self.dims = frame.dims
        v = len(frame.vocab)
        if self.multi:
            self.views = nn.ModuleList(nn.Linear(d, WIDTH) for d in self.dims)
        else:
            self.prefix = nn.Linear(1024, 4 * WIDTH)
        self.tokens = nn.Embedding(v, WIDTH)
        self.position = nn.Embedding(LIMIT + 6, WIDTH)
        self.layers = nn.ModuleList(
            [nn.TransformerEncoderLayer(WIDTH, 4, 128, 0.1, batch_first=True) for _ in range(2)]
        )
        self.head = nn.Linear(WIDTH, v)
        self.topic = nn.Linear(WIDTH, len(frame.topics))
        self.length = nn.Linear(WIDTH, 1)
        self.content = nn.Linear(WIDTH, v)
        if self.block:
            self.mask = nn.Parameter(torch.randn(1, 1, WIDTH))

    def memory(self, x, evidence=None):
        if self.multi:
            parts = x.split(self.dims, dim=1)
            m = torch.stack([view(z) for view, z in zip(self.views, parts)], 1)
        else:
            m = self.prefix(x).view(len(x), 4, WIDTH)
        m = m + self.position(torch.arange(m.size(1)))
        if evidence is not None:
            # Optional caller-supplied verified vocabulary IDs, absent in the benchmark.
            if (
                not self.multi
                or evidence.ndim != 2
                or evidence.shape[0] != len(x)
                or (evidence < 4).any()
            ):
                raise ValueError("expected verified content token IDs for C/D")
            m = torch.cat((m, self.tokens(evidence)), 1)
        return m

    def attend(self, h, mem, mask):
        mask = F.pad(mask, (mem.size(1), 0), value=False)
        for layer in self.layers:
            kv = torch.cat((mem, h), 1)
            a = layer.self_attn(h, kv, kv, attn_mask=mask, need_weights=False)[0]
            h = layer.norm1(h + layer.dropout1(a))
            h = layer.norm2(h + layer._ff_block(h))
        return h

    def forward(self, x, ids, *, tail=False, evidence=None, valid=None):
        mem = self.memory(x, evidence)
        n = ids.size(1)
        i = torch.arange(n)
        clean = self.tokens(ids) + self.position(i + 4)
        causal = i[None, :] > i[:, None]
        if self.block:
            # Query j predicts target j+1 from the clean prefix through its anchor.
            # Neither clean rows nor queries can see a later clean token.
            q = (
                torch.arange(n - 1, n - 1 + BLOCK)
                if tail
                else torch.arange(((n + BLOCK - 1) // BLOCK) * BLOCK)
            )
            anchor = n - 1 + torch.zeros_like(q) if tail else (q // BLOCK) * BLOCK
            masked = self.mask.expand(len(ids), len(q), -1) + self.position(q + 4)
            lower = torch.cat((i[None, :] > anchor[:, None], anchor[None, :] != anchor[:, None]), 1)
            mask = torch.cat((F.pad(causal, (0, len(q)), value=True), lower))
            h = self.attend(torch.cat((clean, masked), 1), mem, mask)
            h = h[:, n : n + (BLOCK if tail else n)]
        else:
            h = self.attend(clean, mem, causal)
        return self.head(h if valid is None else h[valid]), mem.mean(1)


def fit(work, name, resume=None):
    start = time.perf_counter()
    arm, native = name[0], name.endswith("n")
    path = work / (name + ".pt")
    if arm == "A":
        rows, x, _, _ = bank()
        decoder.experiment(
            x, rows, checkpoint=path, native=native, token_limit=LIMIT, coordinates="ambient"
        )
        return
    torch.manual_seed(SEED)
    f = Frame(native)
    model = Persistent(f, arm)
    train = f.encode(f.x, model.multi)
    target = f.encode(f.x)
    index = {w: i for i, w in enumerate(f.vocab)}
    docs = [[index[w] for w in doc] for doc in f.docs]
    ids = nn.utils.rnn.pad_sequence([torch.tensor([1] + d + [2]) for d in docs], batch_first=True)
    df = Counter(w for d in f.docs for w in set(d))
    weights = torch.tensor([1.0 + float(w.isalnum() and df.get(w, 999) <= 4) for w in f.vocab])
    freq = np.stack([np.bincount(d, minlength=len(index)) / len(d) for d in docs]).astype("f")
    semantic = torch.tensor(
        freq.T @ np.linalg.solve(freq @ freq.T + 0.05 * np.eye(len(freq)), target.numpy()),
        dtype=torch.float32,
    )
    bag = torch.tensor(freq > 0, dtype=torch.float32)
    labels = torch.tensor(f.labels)
    lengths = torch.tensor([np.log1p(len(doc)) / 4 for doc in docs], dtype=torch.float32)
    opt = torch.optim.AdamW(model.parameters(), lr=0.002)
    start_epoch = 0
    if resume:
        from fit_state import compact_loss, restart, snapshot
        start_epoch = restart(resume, model, opt)
    for epoch in range(start_epoch, 50):
        for b in torch.randperm(len(docs)).split(32):
            seq = ids[b, : int(ids[b].ne(0).sum(1).max())]
            t = seq[:, 1:]
            if resume:
                logits, ctx = model(train[b], seq[:, :-1], valid=t.ne(0))
                ce, pred = compact_loss(logits, t, weights)
            else:
                logits, ctx = model(train[b], seq[:, :-1])
                ce = F.cross_entropy(logits.flatten(0, 1), t.flatten(), weight=weights, ignore_index=0)
                mask = t.ne(0)
                pred = (logits.softmax(-1) * mask[:, :, None]).sum(1) / mask.sum(1)[:, None]
            loss = (
                ce
                + 0.2 * F.cross_entropy(model.topic(ctx), labels[b])
                + 0.1 * F.mse_loss(model.length(ctx).squeeze(1), lengths[b])
                + 0.1 * F.binary_cross_entropy_with_logits(model.content(ctx), bag[b])
                + 0.2 * (1 - F.cosine_similarity(pred @ semantic, target[b]).mean())
            )
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
        if resume:
            snapshot(resume, epoch+1, model, opt)
        if epoch % 10 == 9:
            print(
                name,
                epoch + 1,
                round(loss.item(), 4),
                round(time.perf_counter() - start, 1),
                flush=True,
            )
    torch.save(dict(model=model.state_dict(), vocab=f.vocab, topics=f.topics), path)


def load(work, name, f):
    path = work / (name + ".pt")
    if not path.is_file():
        path = io.BytesIO(lzma.decompress((work / (name + ".pt.xz")).read_bytes()))
    ck = torch.load(path, map_location="cpu", weights_only=True)
    if ck["vocab"] != f.vocab or ck["topics"] != f.topics:
        raise ValueError("unexpected vocabulary or class order")
    model = (
        decoder.Decoder(len(f.vocab), len(f.topics), LIMIT, 1024)
        if name[0] == "A"
        else Persistent(f, name[0])
    )
    model.load_state_dict(ck["model"])
    return model.eval()


def candidates(logits, prev, count):
    """Greedy with Q10 exclusions. For E also try the second choice at each slot."""
    b, n, _ = logits.shape
    sequences = prev.repeat_interleave(count, 0).tolist()
    for i in range(n):
        s = logits[:, i].repeat_interleave(count, 0)
        s[:, [0, 1, 3]] = -torch.inf
        if prev.size(1) - 1 + i < 3:
            s[:, 2] = -torch.inf
        for j, seq in enumerate(sequences):
            for k in range(len(seq) - 2):
                if seq[k : k + 2] == seq[-2:]:
                    s[j, seq[k + 2]] = -torch.inf
        best = s.argmax(-1)
        if count > 1:
            s.scatter_(1, best[:, None], -torch.inf)
            best[i + 1 :: count] = s[i + 1 :: count].argmax(-1)
        for seq, t in zip(sequences, best.tolist()):
            seq.append(t)
    return torch.tensor(sequences).view(b, count, -1)


def verify(c, x, blocks, evidence=None):
    """Teacher-force C on each proposal. Ignore every position after first EOS."""
    b, k, n = blocks.shape
    seq = blocks.view(-1, n)
    tok = seq[:, -BLOCK:]
    keep = (tok.eq(2).cumsum(1) - tok.eq(2).long()).eq(0)
    ev = None if evidence is None else evidence.repeat_interleave(k, 0)
    scores, ctx = c(x.repeat_interleave(k, 0), seq[:, :-1], evidence=ev)
    lm = scores[:, -BLOCK:].log_softmax(2).gather(2, tok.unsqueeze(2)).squeeze(2)
    support = F.logsigmoid(c.content(ctx)).gather(1, tok).masked_fill(tok.eq(2), 0)
    rank = ((lm + 0.2 * support) * keep).sum(1) / keep.sum(1)
    return blocks[torch.arange(b), rank.view(b, k).argmax(1)]


@torch.inference_mode()
def decode(model, x, vocab, verifier=None, evidence=None, limit=LIMIT):
    if not 4 <= limit <= LIMIT or limit % BLOCK:
        raise ValueError("use a multiple of four from 4 to 256")
    if isinstance(model, decoder.Decoder):
        if evidence is not None or limit != LIMIT:
            raise ValueError("A uses the original decoder settings")
        return decoder.generate(model, x, vocab)
    seq = torch.ones((len(x), 1), dtype=torch.long)
    active = torch.arange(len(x))
    result = [None] * len(x)
    for _ in range(0, limit, BLOCK if model.block else 1):
        ev = None if evidence is None else evidence[active]
        pred, _ = model(x[active], seq, tail=True, evidence=ev)
        block = candidates(
            pred if model.block else pred[:, -1:], seq, 1 if verifier is None else BLOCK + 1
        )
        seq = block[:, 0] if verifier is None else verify(verifier, x[active], block, ev)
        end = seq.eq(2).any(1) | (seq.size(1) - 1 >= limit)
        for j, tokens in zip(active[end].tolist(), seq[end, 1:].tolist()):
            if 2 in tokens:
                tokens = tokens[: tokens.index(2)]
            result[j] = decoder.re.sub(r"\s+([,.;:!?])", r"\1", " ".join(vocab[i] for i in tokens))
        active, seq = active[~end], seq[~end]
        if not len(active):
            break
    return result


class Reader:
    def __init__(self, work, name):
        self.frame = Frame(name.endswith("n"))
        self.model = load(work, name.replace("E", "D"), self.frame)
        self.multi = name[0] in "CDE"
        self.verifier = (
            load(work, name.replace("E", "C"), self.frame) if name.startswith("E") else None
        )

    def profile(self, vector):
        f = self.frame
        y = f.chart(unit([vector]))
        vals = np.exp(-f.gamma * np.maximum(0, 2 - 2 * y @ f.land.T))
        return dict(format="q39-rbf-v1", frame=f.frame_id, readings=vals[0].tolist())

    def from_profile(self, obj):
        if obj.get("format") != "q39-rbf-v1" or obj.get("frame") != self.frame.frame_id:
            raise ValueError("profile does not belong to this landmark frame")
        x = self.frame.from_readings([obj["readings"]], self.multi)
        return decode(self.model, x, self.frame.vocab, self.verifier)[0]

    def __call__(self, vectors, profile=False, verified=()):
        ev = None
        if verified:
            if len(vectors) != 1 or not self.multi:
                raise ValueError("evidence requires one C/D/E input")
            ev = torch.tensor([[self.frame.vocab.index(w) for w in verified]])
        return decode(
            self.model,
            self.frame.encode(vectors, self.multi, profile),
            self.frame.vocab,
            self.verifier,
            ev,
        )


def predict(work, name):
    from reciprocal import load_bank, DATA

    rows, x, _, field = bank()
    reader = Reader(work, name)
    cases = json.loads((DATA / "input.json").read_text())
    prompts = [r[key] for key in ("reference", "probe") for r in cases]
    probes = [load_bank(root, "source", prompts)[7:] for root in (DATA, DATA / "signed")]
    parts = {}
    for profile in (False, True):
        ids = field[:32] if profile else field
        batch = np.vstack([x[ids], *probes])
        outputs = []
        for start in range(0, len(batch), 32):
            outputs.extend(reader(batch[start : start + 32], profile))
        parts["profile" if profile else "direct"] = dict(
            field=outputs[:-14], q15=outputs[-14:-7], q16=outputs[-7:]
        )
    size = sum(
        p.numel() for net in [reader.model, reader.verifier] if net for p in net.parameters()
    )
    result = dict(arm=name, parameters=size, terms=[rows[i]["term"] for i in field], **parts)
    (work / (name + ".json")).write_text(json.dumps(result, ensure_ascii=False) + "\n")
    print(name, size, len(set(parts["direct"]["field"])), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["fit", "predict", "decode", "export", "read", "demo"])
    p.add_argument("work", type=Path)
    p.add_argument("arms", nargs="+", choices=[a + n for a in "ABCDE" for n in ("", "n")])
    p.add_argument("--vector", type=Path, help="JSON list of 1024 numbers")
    p.add_argument("--index", type=int, choices=range(254), metavar="0..253", default=0)
    p.add_argument("--profile", action="store_true")
    p.add_argument(
        "--verified", nargs="*", default=[], help="optional external verified vocabulary words"
    )
    args = p.parse_args()
    torch.set_num_threads(2)
    args.work.mkdir(parents=True, exist_ok=True)
    for name in args.arms:
        if args.command == "fit":
            if name.startswith("E"):
                p.error("E reuses the C and D weights")
            fit(args.work, name)
        elif args.command == "predict":
            predict(args.work, name)
        elif args.command == "demo":
            rows, x, _, field = bank()
            i = field[args.index]
            result = Reader(args.work, name)(x[[i]], args.profile)[0]
            print(
                json.dumps(
                    dict(arm=name, term=rows[i]["term"], generated=result, gold=rows[i]["text"])
                )
            )
        else:
            if not args.vector:
                p.error("supply --vector")
            obj = json.loads(args.vector.read_text())
            reader = Reader(args.work, name)
            if args.command == "export":
                print(json.dumps(reader.profile(obj)))
            elif args.command == "read":
                print(name, reader.from_profile(obj))
            else:
                print(name, reader([obj], args.profile, args.verified)[0])
