"""Regenerate proposals before re-embedding. Neither generator sees the source text."""

import hashlib
import sys
from pathlib import Path

import numpy as np
import torch
from q53_adapt import spans
from q53_data import HERE, load, save, sha
from q54_beam_audit import inputs as q54_inputs
from q54_decoder import decode
from q54_feedback import Beam
from q55_data import batches, embeddings, inventory, panels
from q55_generate import Generator, select
from q55_variants import examples


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def sources(old, prior, root):
    fit = load(root / "fit.json")
    for k, h in fit["code"].items():
        if sha(HERE / k) != h:
            raise ValueError(k)
    for k, h in fit["models"].items():
        if sha(root / k) != h:
            raise ValueError(k)
    full, inputs = embeddings(root, "eval", inventory(root))
    a, b, c = panels()
    texts = [r["text"] for r in a + b] + [
        r[k] for r in c for k in ("claim", "support", "conflict", "missing")
    ]
    if {t.casefold() for t in texts} & {t.casefold() for t in examples()}:
        raise ValueError("overlap")
    previous, x = q54_inputs(old, prior)
    full.update(zip(previous[:128], x[:128], strict=True))
    labels = texts + previous[:128]
    if len(set(labels)) != 576:
        raise ValueError("duplicate")
    return sorted(labels, key=digest), full, inputs


def prepare(old, prior, root):
    torch.set_num_threads(1)
    texts, bank, _ = sources(old, prior, root)
    x = np.stack([bank[t] for t in texts])
    baseline = root / "decoder.npz"
    predictor = Generator(root)
    beam = Beam(baseline)
    groups = []
    for row, b in zip(x, decode(baseline, x), strict=True):
        strings = list(dict.fromkeys([b, *beam(row)]))
        previous = {
            "route": "caption",
            "options": [{"text": s, "frame": None} for s in strings],
        }
        generated = predictor.propose(row)
        for q in (previous, generated):
            assert 1 <= len(q["options"]) <= 9
            assert all(s["text"].strip() for s in q["options"])
        groups.append({"q54": previous, "q55": generated})
    save(root / "proposals.json", groups)
    prompts = all_candidates(groups)
    batches(root, "pick", prompts)
    print(len(prompts), sha(root / "proposals.json"))


def all_candidates(groups):
    return sorted(
        {
            s
            for pair in groups
            for v in pair.values()
            for r in v["options"]
            for s in [r["text"], *spans(r["text"])]
        }
    )


def freeze(old, prior, root):
    texts, bank, inputs = sources(old, prior, root)
    groups = load(root / "proposals.json")
    data, batch = embeddings(root, "pick", all_candidates(groups))
    decisions = {}
    for s, g in zip(texts, groups, strict=True):
        decisions[digest(s)] = {
            k: select(bank[s], v, [data[o["text"]] for o in v["options"]])
            for k, v in g.items()
        }
    save(root / "returns.json", decisions)
    save(
        root / "seal.json",
        {
            "sha256": {
                n: sha(root / n) for n in ["fit.json", "proposals.json", "returns.json"]
            },
            "eval": inputs,
            "pick": batch,
            "n": len(texts),
            "generated_and_windows": len(data),
            "panel_files": {
                k: sha(HERE / k)
                for k in ("q55_open.json", "q55_phrases.json", "q55_frames.py")
            },
            "encoder": "@cf/baai/bge-m3",
            "pooling": "cls",
            "width": 1024,
        },
    )


if __name__ == "__main__":
    {"prepare": prepare, "freeze": freeze}[sys.argv[1]](*map(Path, sys.argv[2:]))
