"""Ordered next-token reconstruction. No evaluation labels in fitting."""

import argparse, hashlib, json, os, time
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from subword_bridge import Corrector, unit, tangent, c
from integration_data import get


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def corpus(w):
    reserved = {r["text"].strip().casefold() for r in c.bank()[0]}
    reserved.update(
        s.strip().casefold() for s in json.loads((w / "word.json").read_text())
    )
    x = []
    texts = []
    for item in get("integration/pretraining.json"):
        p = w / "glosses" / item["start"]
        assert (
            digest(p.with_suffix(".txt")) == item["textSHA"]
            and digest(p.with_suffix(".f32")) == item["sha256"]
        )
        X = np.fromfile(p.with_suffix(".f32"), "<f4").reshape(1000, 1024)
        ss = json.loads(p.with_suffix(".txt").read_text())
        assert len(ss) == len(X)
        for s in ss:
            k = s.strip().casefold()
            assert k and k not in reserved
            reserved.add(k)
        texts.extend(ss)
        x.append(X)
    assert len(texts) == 50000
    return unit(np.vstack(x).astype(float)), texts


def model(w, seed, threads):
    m = Corrector(w / "flan")
    torch.set_num_threads(threads)
    torch.manual_seed(seed)
    for l in m.bridge.modules():
        if isinstance(l, torch.nn.Linear):
            l.reset_parameters()
    m.optimizer = torch.optim.AdamW(m.bridge.parameters(), lr=0.0006)
    return m


def pack(m, x, y=None):
    parts = list(m.frame.encode(x, True).split(m.frame.dims, 1))
    a = torch.tensor(x, dtype=torch.float32)
    b = torch.zeros_like(a) if y is None else torch.tensor(y, dtype=torch.float32)
    return parts + [32 * b, 32 * tangent(a, b), torch.zeros_like(a)]


def ordered_loss(lm, h, target, mask):
    z = lm.decoder(
        input_ids=lm._shift_right(target),
        encoder_hidden_states=h,
        encoder_attention_mask=mask,
        use_cache=False,
    ).last_hidden_state
    valid = target != -100
    z = z[valid]
    if lm.config.tie_word_embeddings:
        z = z * (lm.model_dim**-0.5)
    logits = lm.lm_head(z)
    return F.cross_entropy(logits.float(), target[valid])


def train(
    m,
    x,
    text,
    w,
    run,
    phase,
    seed,
    epochs=1,
    old=None,
    init=None,
    lr=0.0006,
    precision="bf16",
):

    ids = m.tok(text, add_special_tokens=True, verbose=False).input_ids
    assert max(map(len, ids)) <= 512
    opt = m.optimizer
    for g in opt.param_groups:
        g["lr"] = lr
    data = pack(m, x, old[0] if old else None)
    with torch.no_grad():
        empty = m.lm.encoder(**m.tok([""], return_tensors="pt")).last_hidden_state
    rng = np.random.default_rng(seed)
    batch = []
    for epoch in range(epochs):
        order = sorted(rng.permutation(len(ids)), key=lambda i: len(ids[i]))
        bins = []
        while order:
            k = min(96, max(1, 1536 // len(ids[order[-1]])))
            bins.append(order[-k:])
            del order[-k:]
        rng.shuffle(bins)
        batch.extend(bins)
    state = run / (phase + ".resume")
    config = dict(
        seed=seed,
        epochs=epochs,
        precision=precision,
        n=len(ids),
        maxLength=max(map(len, ids)),
        lr=lr,
        phase=phase,
        signature=hashlib.sha256(
            x.tobytes()
            + json.dumps(text).encode()
            + (b"" if not old else old[0].tobytes() + json.dumps(old[1]).encode())
        ).hexdigest(),
    )
    start = 0
    history = []
    if state.exists():
        ck = torch.load(state, weights_only=True, map_location="cpu")
        assert ck["config"] == config
        start = ck["step"]
        history = ck["history"]
        m.bridge.load_state_dict(ck["bridge"])
        opt.load_state_dict(ck["optimizer"])
    elif init:
        m.bridge.load_state_dict(
            torch.load(init, map_location="cpu", weights_only=True)
        )
    clock = time.time()
    for j in range(start, len(batch)):
        idx = batch[j]
        target = torch.full(
            (len(idx), max(len(ids[i]) for i in idx)), -100, dtype=torch.long
        )
        for row, i in enumerate(idx):
            target[row, : len(ids[i])] = torch.tensor(ids[i])
        memory = m.bridge([v[idx] for v in data])
        if old:
            tok = m.tok([old[1][i] for i in idx], padding=True, return_tensors="pt")
            with torch.no_grad():
                prev = m.lm.encoder(**tok).last_hidden_state
            mask = torch.cat(
                [torch.ones(memory.shape[:2], dtype=torch.long), tok.attention_mask], 1
            )
        else:
            prev = empty.expand(len(idx), -1, -1)
            mask = None
        h = torch.cat([memory, prev], dim=1)
        opt.zero_grad(set_to_none=True)
        with torch.autocast("cpu", dtype=torch.bfloat16, enabled=precision == "bf16"):
            loss = ordered_loss(m.lm, h, target, mask)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(
            m.bridge.parameters(), 1, error_if_nonfinite=True
        )
        opt.step()
        history.append((len(idx), int((target != -100).sum()), float(loss.detach())))
        if j in (0, 4, 9) or (j + 1) % 25 == 0 or j + 1 == len(batch):
            print(
                phase,
                j + 1,
                len(batch),
                history[-1],
                round(time.time() - clock, 2),
                flush=True,
            )
        if (j + 1) % 50 == 0 or j + 1 == len(batch):
            torch.save(
                dict(
                    bridge=m.bridge.state_dict(),
                    optimizer=opt.state_dict(),
                    step=j + 1,
                    history=history,
                    config=config,
                ),
                state.with_suffix(".tmp"),
            )
            os.replace(state.with_suffix(".tmp"), state)
            if phase == "external" and j + 1 == 100:
                import shutil

                shutil.copyfile(state, run / "draft.resume")
    out = run / (phase + ".pt")
    torch.save(m.bridge.state_dict(), out)
    config.update(
        checkpoint=digest(out),
        tokens=sum(v[1] for v in history),
        examples=sum(v[0] for v in history),
        loss=sum(v[1] * v[2] for v in history) / sum(v[1] for v in history),
        steps=len(history),
    )
    (run / (phase + ".json")).write_text(json.dumps(config, indent=2) + "\n")
    return config


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("run", type=Path)
    p.add_argument("--threads", type=int, default=5)
    p.add_argument("--seed", type=int, default=34245)
    p.add_argument("--precision", choices=["bf16", "fp32"], default="bf16")
    a = p.parse_args()
    a.run.mkdir(exist_ok=True, parents=True)
    x, ss = corpus(a.work)
    m = model(a.work, a.seed, a.threads)
    train(m, x, ss, a.work, a.run, "external", a.seed, precision=a.precision)
