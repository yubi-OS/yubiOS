"""Acquire predeclared text, generate sealed proposals, and read one vector at a time.

The only inputs to inference are lists of plain texts for embedding, frozen
parameters and keyed 1024-coordinate CLS matrices. Truth enters scoring separately.
"""

import sys
from pathlib import Path

import numpy as np
import ssm
import ssm_codec
import torch
from q53_data import load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator, parse
from q56v_acquire import returns, verify
from q56v_mutex import choose_one
from q57_cache import stream

SURFACES = (0, 1, 2, 3, 4, 8)


def mirror(group):
    if group["route"] != "event":
        return []
    opts = group["options"]
    if len(opts) != 9:
        raise ValueError("requires the frozen Q55b event list")
    a, b = (opts[0]["frame"][k] for k in ("actor", "recipient"))
    texts = []
    for j in SURFACES:
        o = opts[j]
        if o["frame"] != opts[0]["frame"]:
            raise ValueError("unmatched fact")
        s = o["text"].replace(a, "@").replace(b, a).replace("@", b)
        if parse(s) != dict(o["frame"], actor=b, recipient=a):
            raise ValueError("invalid role reversal")
        texts.append(s)
    if texts[0] != opts[5]["text"]:
        raise ValueError("unaligned reverse")
    return texts


def inputs(panel, root):
    texts = sorted({r["text"] for r in load(panel)}, key=digest)
    if len(texts) != 352:
        raise ValueError("expected 352 inputs")
    batches(root, "source", texts)


def propose(weights, root):
    verify(weights)
    src, meta = stream(root, "source")
    gen = Generator(weights)
    groups = {digest(t): gen.propose(x) for t, x in src.items()}
    save(root / "proposals.json", groups)
    primary = returns(groups)
    new = sorted(
        {s for g in groups.values() for s in mirror(g)} - set(primary), key=digest
    )
    batches(root, "feedback", primary)
    batches(root, "mirror", new)
    info = {
        "source": meta,
        "weights": sha(weights / "direction.npz"),
        "proposals": sha(root / "proposals.json"),
        "rows": len(src),
        "events": sum(g["route"] == "event" for g in groups.values()),
        "entries": sum(len(g["options"]) for g in groups.values()),
        "strings": len(primary),
        "extra": len(new),
        "primary": digest("\n".join(primary)),
        "mirrors": digest("\n".join(new)),
    }
    save(root / "lists.json", info)
    print(info)


def prep(root):
    lock = load(root / "lists.json")
    src, meta = stream(root, "source")
    if sha(root / "proposals.json") != lock["proposals"] or meta != lock["source"]:
        raise ValueError("source or list drift")
    groups = load(root / "proposals.json")
    bank, fmeta = stream(root, "feedback")
    extra, emeta = stream(root, "mirror")
    if returns(groups) != list(bank) or set(extra) != {
        s for g in groups.values() for s in mirror(g)
    } - set(bank):
        raise ValueError("feedback mismatch")
    for texts, key in [(bank, "primary"), (extra, "mirrors")]:
        if lock[key] != digest("\n".join(texts)):
            raise ValueError(key)
    return src, groups, {**bank, **extra}, {"feedback": fmeta, "mirrors": emeta}


class Offline:
    def __init__(self, d):
        self.d = d

    def get(self, texts):
        return {s: self.d[s] for s in texts}


def rank(weights, root):
    src, groups, bank, meta = prep(root)
    model = verify(weights)
    gen = Generator(weights)
    picks = {}
    for t, x in src.items():
        k = digest(t)
        g = groups[k]
        t0, v = ssm_codec.unpack(ssm_codec.pack(t, x))
        if t != t0 or x.tobytes() != v.tobytes():
            raise ValueError("lossless")
        keys = np.stack([bank[o["text"]] for o in g["options"]])
        raw = ssm.decode(v, gen, Offline(bank), selector=model)
        for key, val in g.items():
            if raw[key] != val:
                raise ValueError("proposal drift")
        p = choose_one(model, x, g, keys)
        if raw["verified"] or raw["selected"]["index"] != p["q56"]:
            raise ValueError("runtime drift")
        c = raw["selected"]["caption"]
        p["back"] = model.select(bank[c], g, keys)["index"]
        reread = gen.propose(bank[c])
        p["reread"] = reread
        picks[k] = p
    save(root / "picks.json", picks)
    missing = sorted(
        {o["text"] for p in picks.values() for o in p["reread"]["options"]}
        - bank.keys(),
        key=digest,
    )
    if missing:
        batches(root, "return", missing)
    save(
        root / "rank.json",
        dict(
            lists=sha(root / "lists.json"),
            picks=sha(root / "picks.json"),
            **meta,
            source_exact=len(src),
            q56_runtime=len(picks),
            missing=len(missing),
            missing_sha=digest("\n".join(missing)),
        ),
    )
    print("frozen", len(picks), "extra return keys", len(missing))


def finish(weights, root):
    _src, groups, bank, meta = prep(root)
    lock = load(root / "rank.json")
    if (
        lock["lists"] != sha(root / "lists.json")
        or lock["picks"] != sha(root / "picks.json")
        or any(lock[k] != v for k, v in meta.items())
    ):
        raise ValueError("decision drift")
    extra, keymeta = stream(root, "return") if lock["missing"] else ({}, {})
    if lock["missing_sha"] != digest("\n".join(extra)):
        raise ValueError("return keys")
    picks = load(root / "picks.json")
    model = verify(weights)
    gen = Generator(weights)
    offline = Offline({**bank, **extra})
    received = {}
    for k, g in groups.items():
        p = picks[k]
        c = g["options"][p["q56"]]["text"]
        result = ssm.decode(bank[c], gen, offline, selector=model)
        if result["verified"] or result["options"] != p["reread"]["options"]:
            raise ValueError("return drift")
        received[k] = result["selected"]["caption"]
    save(root / "received.json", received)
    save(
        root / "return-lock.json",
        {
            "rank": sha(root / "rank.json"),
            "cache": keymeta,
            "received": sha(root / "received.json"),
        },
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    cmd, x, y = sys.argv[1:]
    {"inputs": inputs, "propose": propose, "rank": rank, "finish": finish}[cmd](
        Path(x), Path(y)
    )
