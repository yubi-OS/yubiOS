"""Frozen T5 bridge with a trainable tangent corrector and an embedding callback."""

import argparse, json, hashlib
from pathlib import Path
import numpy as np
import torch
from torch import nn
from integration_data import c, unit, save


def tangent(x, y):
    # Project the target chord into the tangent at the current prediction.
    return x - (x * y).sum(-1, keepdims=True) * y


def protected(s, slots):
    if not all(isinstance(v, str) and v.strip() for v in slots):
        raise ValueError("blank protected span")
    return " ".join([*slots, s]).strip()


def improve(old, candidates, target, embed, role=None, *, minimum=None):
    """Prefer best admissible cosine. An incumbent is passed explicitly.
    Without an incumbent a supplied role constraint must have positive support.
    No candidate may reduce incumbent support. Ties use the lexical order.
    """
    unique = sorted(set(candidates))
    if not unique:
        return old
    z = unit(np.asarray(embed(unique), float))
    if z.shape != (len(unique), len(target)):
        raise ValueError("encoder shape")
    eligible = []
    for text, v in zip(unique, z, strict=True):
        cosine = float(target @ v)
        score = 0.0 if role is None else float(role(text))
        if not np.isfinite([cosine, score]).all():
            raise ValueError("nonfinite candidate")
        if minimum is not None and score < minimum:
            continue
        if role is not None and minimum is None and old is None and score <= 0:
            continue
        if old is not None and (cosine <= old[2] + 1e-8 or score < old[3]):
            continue
        eligible.append((text, v, cosine, score))
    return max(eligible, key=lambda row: (row[2], row[3]), default=old)


class Bridge(nn.Module):
    def __init__(self, dims, width):
        super().__init__()
        self.maps = nn.ModuleList(nn.Linear(k, 128) for k in dims + [1024, 1024, 1024])
        self.queries = nn.Parameter(torch.randn(8, 128) * 0.05)
        self.layers = nn.ModuleList(
            nn.MultiheadAttention(128, 4, batch_first=True) for _ in range(2)
        )
        self.out = nn.Sequential(nn.LayerNorm(128), nn.Linear(128, width))

    def forward(self, parts):
        values = torch.stack([f(x) for f, x in zip(self.maps, parts, strict=True)], 1)
        q = self.queries.expand(len(values), -1, -1)
        for layer in self.layers:
            q = q + layer(q, values, values, need_weights=False)[0]
        return self.out(q)


class Corrector:
    def __init__(self, path):
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        torch.manual_seed(34244)
        torch.set_num_threads(1)
        self.tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
        self.lm = (
            AutoModelForSeq2SeqLM.from_pretrained(path, local_files_only=True)
            .requires_grad_(False)
            .eval()
        )
        self.frame = c.Frame()
        self.bridge = Bridge(self.frame.dims, self.lm.config.d_model)
        self.optimizer = torch.optim.AdamW(self.bridge.parameters(), lr=0.002)

    def memory(self, x, current=None, text=None, lexical=None, tokens=None):
        from transformers.modeling_outputs import BaseModelOutput

        x = c.unit(x)
        views = list(self.frame.encode(x, True).split(self.frame.dims, dim=1))
        y = np.zeros_like(x) if current is None else c.unit(current)
        extra = (
            np.zeros_like(x)
            if tokens is None
            else unit(np.asarray(tokens).mean(axis=1))
        )
        if extra.shape != x.shape:
            raise ValueError("token representation width")
        h = self.bridge(
            views
            + [
                torch.tensor(v, dtype=torch.float32)
                for v in [32 * y, 32 * tangent(x, y), extra]
            ]
        )
        # Optional sparse lexical input from a separate caller, never imputed from test terms.
        phrases = text if text is not None else [""] * len(x)
        if lexical is not None:
            phrases = [
                s + " " + " ".join(sorted(weights, key=weights.get, reverse=True)[:12])
                for s, weights in zip(phrases, lexical, strict=True)
            ]
        if len(phrases) != len(x):
            raise ValueError("batch order")
        tok = self.tok(
            phrases,
            padding=True,
            truncation=True,
            max_length=getattr(self, "context_limit", 64),
            return_tensors="pt",
        )
        with torch.no_grad():
            old = self.lm.encoder(**tok).last_hidden_state
        mask = torch.cat(
            [torch.ones(h.shape[:2], dtype=torch.long), tok.attention_mask], 1
        )
        return dict(
            encoder_outputs=BaseModelOutput(last_hidden_state=torch.cat([h, old], 1)),
            attention_mask=mask,
        )

    def fit(self, x, texts, epochs=1, batch=8, lexical=None, tokens=None):
        # Distinct nearby training rows act as imperfect hypotheses for stage two.
        x = c.unit(x)
        if len(texts) != len(x) or len(x) < 2:
            raise ValueError("pairs")
        rng = np.random.default_rng(34244)
        for stage in range(2):
            for _ in range(epochs):
                order = rng.permutation(len(x))
                for i in range(0, len(order), batch):
                    ids = order[i : i + batch]
                    old = None
                    if stage:
                        score = x[ids] @ x.T
                        score[np.arange(len(ids)), ids] = -np.inf
                        old = score.argmax(1)
                    args = self.memory(
                        x[ids],
                        None if old is None else x[old],
                        None if old is None else [texts[j] for j in old],
                        None if lexical is None else [lexical[j] for j in ids],
                        None if tokens is None else tokens[ids],
                    )
                    t = self.tok(
                        [texts[j] for j in ids],
                        padding=True,
                        truncation=True,
                        max_length=40,
                        return_tensors="pt",
                    )
                    loss = self.lm(
                        **args,
                        labels=t.input_ids.masked_fill(t.attention_mask == 0, -100),
                        use_cache=False,
                    ).loss
                    self.optimizer.zero_grad()
                    loss.backward()
                    nn.utils.clip_grad_norm_(self.bridge.parameters(), 1.0)
                    self.optimizer.step()
        return float(loss.detach())

    @torch.no_grad()
    def beam(self, x, old=None, slots=(), lexical=None, tokens=None):
        args = self.memory(
            x[None],
            None if old is None else old[1][None],
            None if old is None else [old[0]],
            lexical,
            tokens,
        )
        ids = self.lm.generate(
            **args,
            num_beams=4,
            num_return_sequences=4,
            max_new_tokens=40,
            no_repeat_ngram_size=3,
        )
        return [
            protected(t, slots)
            for t in self.tok.batch_decode(ids, skip_special_tokens=True)
            if t.strip()
        ]

    def decode(self, x, embed, slots=(), role=None, rounds=3, **optional):
        if not 3 <= rounds <= 5:
            raise ValueError("3 to 5 corrections")
        x = unit(x)
        best = None
        path = []
        for i in range(rounds + 1):
            options = self.beam(x, best, slots, **optional)
            best = improve(best, options, x, embed, role)
            if best is None:
                break
            path.append((best[0], best[2]))
        return path


def bulk(model, folder):
    # Bound the pairwise search by shard. All external text must be distinct from Schema.
    reserved = {r["text"].strip().casefold() for r in c.bank()[0]}
    seen = set()
    pairs = []
    for f in sorted(folder.glob("*.json")):
        item = json.loads(f.read_text())
        raw = f.with_suffix(".f32").read_bytes()
        if (
            item["model"] != "@cf/baai/bge-m3"
            or item["pooling"] != "cls"
            or hashlib.sha256(raw).hexdigest() != item["sha256"]
        ):
            raise ValueError(f)
        xs = np.frombuffer(raw, "<f4").reshape(-1, 1024)
        text = item["texts"]
        if not 2 <= len(text) <= 2048 or len(text) != len(xs):
            raise ValueError("shard length")
        for s in text:
            key = s.strip().casefold()
            if not key or key in reserved or key in seen:
                raise ValueError("held-out or duplicate text")
            seen.add(key)
        pairs.append(f)
    if not 50000 <= len(seen) <= 500000:
        raise ValueError("need 50K to 500K aligned pairs")
    for f in pairs:
        x = np.fromfile(f.with_suffix(".f32"), "<f4").reshape(-1, 1024)
        model.fit(x, json.loads(f.read_text())["texts"])
    return len(seen)


def stage(model, folder, k, held, x):
    prev = [None] * len(held)
    for j in range(k):
        candidates = json.loads((folder / f"beam{j}.json").read_text())
        seq = json.loads((folder / f"bridge{j}.json").read_text())
        bank = dict(
            zip(
                seq,
                np.fromfile(folder / f"bridge{j}.f32", "<f4").reshape(-1, 1024),
                strict=True,
            )
        )
        prev = [
            improve(
                old, opts, unit(x[i].astype(float)), lambda ss: [bank[t] for t in ss]
            )
            for i, old, opts in zip(held, prev, candidates, strict=True)
        ]
    if k == 4:
        return prev
    candidates = [
        model.beam(x[i].astype(float), old) for i, old in zip(held, prev, strict=True)
    ]
    (folder / f"beam{k}.json").write_text(json.dumps(candidates))
    (folder / f"bridge{k}.json").write_text(
        json.dumps(list(dict.fromkeys(t for beam in candidates for t in beam)))
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("lm", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("step", choices=["fit", "0", "1", "2", "3", "score"])
    p.add_argument("--corpus", type=Path)
    a = p.parse_args()
    path = a.work / "bridge.pt"
    rows, x, ref, held = c.bank()
    held = held[:12]
    if a.step == "score":
        stages = []
        for j in range(1, 5):
            candidates = json.loads((a.work / f"beam{j-1}.json").read_text())
            seq = json.loads((a.work / f"bridge{j-1}.json").read_text())
            table = dict(
                zip(
                    seq,
                    np.fromfile(a.work / f"bridge{j-1}.f32", "<f4").reshape(-1, 1024),
                    strict=True,
                )
            )
            old = stages[-1] if stages else [None] * len(held)
            stages.append(
                [
                    improve(
                        v,
                        opts,
                        unit(x[i].astype(float)),
                        lambda ss: [table[t] for t in ss],
                    )
                    for i, v, opts in zip(held, old, candidates, strict=True)
                ]
            )
        save(
            "bridge.json",
            [
                dict(
                    term=rows[i]["term"],
                    steps=[
                        None if s[b] is None else [s[b][0], s[b][2]] for s in stages
                    ],
                    exact=bool(stages[-1][b] and stages[-1][b][0] == rows[i]["text"]),
                )
                for b, i in enumerate(held)
            ],
        )
    else:
        model = Corrector(a.lm)
        if a.step == "fit":
            if a.corpus:
                print(bulk(model, a.corpus))
            else:
                print(model.fit(x[ref], [rows[i]["text"] for i in ref]))
            torch.save(model.bridge.state_dict(), path)
        else:
            model.bridge.load_state_dict(
                torch.load(path, weights_only=True, map_location="cpu")
            )
            stage(model, a.work, int(a.step), held, x)
