"""Read arbitrary dense rows. Only call the optional re-embedder on generated text."""

from pathlib import Path
import argparse, json, time, hashlib
import torch, numpy as np
from ordered_train import model, train, digest
from ordered_data import pairs, field
from subword_bridge import improve, c
from review_bank import record


def output(p, obj):
    tmp = p.with_suffix(".writing")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False))
    tmp.replace(p)


def restore(w, p, threads=3):
    m = model(w, 34245, threads)
    obj = torch.load(p, weights_only=True, map_location="cpu")
    m.bridge.load_state_dict(obj["bridge"] if "bridge" in obj else obj)
    m.bridge.eval()
    m.context_limit = 512
    return m


@torch.inference_mode()
def proposals(m, x, prev=None, width=4, limit=320, precision=True):
    if not 1 <= width <= 8 or not 1 <= limit <= 512:
        raise ValueError("generation budget")
    x = c.unit(x)
    if prev is not None and any(z is None for z in prev):
        if len(prev) != len(x):
            raise ValueError("row count")
        # Only rows with a valid previous text get correction memory.
        valid = [i for i, r in enumerate(prev) if r is not None]
        out = [[] for _ in x]
        if valid:
            rows = proposals(
                m, x[valid], [prev[i] for i in valid], width, limit, precision
            )
            for i, r in zip(valid, rows, strict=True):
                out[i] = r
        return out
    out = []
    size = 64 // width
    for i in range(0, len(x), size):
        v = x[i : i + size]
        if len(x) > 100 or prev is not None:
            print("generating", i, len(x), flush=True, file=__import__("sys").stderr)
        if prev is None:
            args = m.memory(v)
        else:
            h = prev[i : i + size]
            args = m.memory(v, np.stack([t[1] for t in h]), [t[0] for t in h])
        with torch.autocast("cpu", dtype=torch.bfloat16, enabled=precision):
            ids = m.lm.generate(
                **args,
                num_beams=width,
                num_return_sequences=width,
                max_new_tokens=limit,
                use_cache=True,
                **(
                    {"early_stopping": True, "repetition_penalty": 1.2}
                    if width > 1
                    else {}
                )
            )
        lines = m.tok.batch_decode(ids, skip_special_tokens=True)
        for k in range(0, len(lines), width):
            out.append(
                list(
                    dict.fromkeys(s.strip() for s in lines[k : k + width] if s.strip())
                )
            )
    return out


def write_beams(dest, beams):
    output(dest.with_suffix(".beams"), beams)
    output(
        dest.with_suffix(".json"), list(dict.fromkeys(t for row in beams for t in row))
    )


def select(dest, x, prev=None):
    seq = json.loads(dest.with_suffix(".json").read_text())
    a = c.unit(np.fromfile(dest.with_suffix(".f32"), "<f4").reshape(len(seq), 1024))
    table = dict(zip(seq, a, strict=True))
    beams = json.loads(dest.with_suffix(".beams").read_text())
    old = [None] * len(x) if prev is None else prev
    return [
        improve(t, opts, v, lambda ss: [table[q] for q in ss])
        for t, opts, v in zip(old, beams, x, strict=True)
    ]


def make_drafts(w, run):
    x, ss = pairs(w)
    p = run / "draft.resume"
    ck = torch.load(p, weights_only=True, map_location="cpu")
    assert ck["config"]["phase"] == "external" and ck["step"] == 100
    m = restore(w, p, 2)
    out = proposals(m, x, width=1, limit=96)
    ids = [i for i, z in enumerate(out) if z]
    write_beams(run / "draft", out)
    output(
        run / "draft-info.json",
        dict(
            training=ck["config"],
            step=ck["step"],
            examples=sum(z[0] for z in ck["history"]),
            kept=len(ids),
            total=len(x),
            texts=digest(run / "draft.json"),
        ),
    )
    print(len(ids), len(x), flush=True)


def tune(w, run, seed, threads):
    x, ss = pairs(w)
    m = model(w, seed, threads)
    h = select(run / "draft", x)
    idx = [i for i, a in enumerate(h) if a is not None]
    old = (np.stack([h[i][1] for i in idx]), [h[i][0] for i in idx])
    dest = run / str(seed)
    dest.mkdir(exist_ok=True)
    train(m, x, ss, w, dest, "adapt", seed, init=run / "external.pt", lr=0.0003)
    train(
        m, x[idx], [ss[i] for i in idx], w, dest, "correct", seed, old=old, lr=0.00015
    )


def phase(w, run, path, k, threads):
    x = field(w)
    dest = run / path
    m = restore(w, dest.with_suffix(".pt"), threads)
    h = None
    for j in range(k):
        h = select(Path(str(dest) + str(j)), x, h)
        if any(v is None for v in h):
            raise ValueError("empty candidate row")
    now = time.time()
    beams = proposals(m, x, h)
    write_beams(Path(str(dest) + str(k)), beams)
    print(k, len(beams), sum(map(len, beams)), round(time.time() - now, 2), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("run", type=Path)
    p.add_argument("action", choices=["draft", "tune", "read", "field"])
    p.add_argument("--seed", type=int, default=34245)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--weights", default="34245/correct")
    p.add_argument("--step", type=int, choices=range(4), default=0)
    p.add_argument("--input", type=Path)
    a = p.parse_args()
    if a.action == "draft":
        make_drafts(a.work, a.run)
    elif a.action == "tune":
        tune(a.work, a.run, a.seed, a.threads)
    elif a.action == "field":
        phase(a.work, a.run, a.weights, a.step, a.threads)
    else:
        if a.input is None:
            p.error("provide --input rows.f32")
        m = restore(a.work, (a.run / a.weights).with_suffix(".pt"), a.threads)
        x = np.fromfile(a.input, "<f4").reshape(-1, 1024)
        print(json.dumps(proposals(m, x), ensure_ascii=False))
