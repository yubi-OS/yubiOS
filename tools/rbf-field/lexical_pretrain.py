"""Low-cost bridge pretraining with frozen SentencePiece targets before LM fitting."""

import argparse, hashlib, json, time
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from integration_data import c, unit
from subword_bridge import Corrector, tangent


def train_shard(model, x, text):
    # No decoder forward pass here. Align the memory to the mean target token
    # embedding by within-batch contrastive loss, then train generation separately.
    x = unit(x.astype(float))
    t = model.tok(
        text,
        padding=True,
        truncation=True,
        max_length=64,
        add_special_tokens=False,
        return_tensors="pt",
    )
    ids = t.input_ids
    with torch.no_grad():
        target = torch.stack(
            [
                model.lm.shared(row[m.bool()]).mean(0)
                for row, m in zip(ids, t.attention_mask, strict=True)
            ]
        )
        target = F.normalize(target - target.mean(0))
    parts = list(model.frame.encode(x, True).split(model.frame.dims, dim=1))
    sim = x @ x.T
    np.fill_diagonal(sim, -np.inf)
    index = sim.argmax(1)
    values = []
    for y in (np.zeros_like(x), x[index]):
        extra = [
            torch.tensor(z, dtype=torch.float32)
            for z in (32 * y, 32 * tangent(x, y), np.zeros_like(y))
        ]
        total = 0
        for batch in np.array_split(np.arange(len(x)), 8):
            h = model.bridge([v[batch] for v in parts + extra]).mean(1)
            logits = F.normalize(h - h.mean(0)) @ target[batch].T / 0.07
            truth = torch.arange(len(batch))
            loss = (
                F.cross_entropy(logits, truth) + F.cross_entropy(logits.T, truth)
            ) / 2
            model.optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(
                model.bridge.parameters(), 1.0, error_if_nonfinite=True
            )
            model.optimizer.step()
            total += float(loss.detach()) * len(batch)
        values.append(total / len(x))
    return values


def run(path, src, dest, wait):
    dest.mkdir(parents=True, exist_ok=True)
    model = Corrector(path)
    for group in model.optimizer.param_groups:
        group["lr"] = 0.0005
    rows, X, ref, _ = c.bank()
    seen = {r["text"].strip().casefold() for r in rows}
    history = []
    files = sorted(src.glob("*.txt"))
    if len(files) != 50:
        raise ValueError("expected 50 gloss shards")
    for f in files:
        manifest = f.with_suffix(".json")
        stop = time.monotonic() + wait
        while (
            not manifest.exists() or not manifest.stat().st_size
        ) and time.monotonic() < stop:
            time.sleep(5)
        rec = json.loads(manifest.read_text())
        text = json.loads(f.read_text())
        raw = f.with_suffix(".f32").read_bytes()
        if (
            rec["texts"] != text
            or rec["model"] != "@cf/baai/bge-m3"
            or rec["pooling"] != "cls"
            or hashlib.sha256(raw).hexdigest() != rec["sha256"]
            or len(text) != 1000
        ):
            raise ValueError(f)
        for s in text:
            key = s.strip().casefold()
            if not key or key in seen:
                raise ValueError("contamination")
            seen.add(key)
        loss = train_shard(model, np.frombuffer(raw, "<f4").reshape(1000, 1024), text)
        history.append(
            dict(
                start=f.stem,
                sha256=rec["sha256"],
                textSHA=hashlib.sha256(f.read_bytes()).hexdigest(),
                loss=loss,
            )
        )
        (dest / "progress.json").write_text(json.dumps(history, indent=2) + "\n")
        torch.save(model.bridge.state_dict(), dest / "lexical.pt")
        print(len(history), loss, flush=True)
    model.optimizer = torch.optim.AdamW(model.bridge.parameters(), lr=0.002)
    print("reference loss", model.fit(X[ref], [rows[i]["text"] for i in ref]))
    torch.save(model.bridge.state_dict(), dest / "bridge.pt")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ["path", "src", "dest"]:
        p.add_argument(arg, type=Path)
    p.add_argument("--wait", type=int, default=0)
    a = p.parse_args()
    run(a.path, a.src, a.dest, a.wait)
