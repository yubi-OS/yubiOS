"""Seal all new proposals before any Q56 ranking. No labels go to the decoder."""

import sys
from pathlib import Path

import torch
from q53_data import HERE, load, save, sha
from q55_data import batches, embeddings
from q55_freeze import digest
from q55b_generate import Generator
from q55b_reference import training
from q56_lock import D, snapshot


def prompts():
    panel = HERE / "q56_blind.json"
    if sha(panel) != load(D / "protocol.json")["blind_sha256"]:
        raise ValueError("changed test file")
    texts = sorted((r["text"] for r in load(panel)), key=digest)
    if len(set(texts)) != 96 or set(texts) & set(training()):
        raise ValueError("duplicate or training overlap")
    return texts


def options(groups):
    return sorted({o["text"] for g in groups.values() for o in g["options"]})


def prepare(root, dest):
    torch.set_num_threads(1)
    texts = prompts()
    locked = load(D / "history.json")
    for f, h in locked["code"].items():
        if sha(HERE / f) != h:
            raise ValueError(f)
    for f, h in locked["files"].items():
        if sha(root / f) != h:
            raise ValueError(f)
    if set(texts) & set(load(root / "language.json")) or set(map(digest, texts)) & set(
        locked["ordered_lists"]
    ):
        raise ValueError("historical overlap")
    src, meta = embeddings(dest, "new", texts)
    model = Generator(root)
    groups = {digest(t): model.propose(src[t]) for t in texts}
    path = dest / "proposals.json"
    save(path, groups)
    items = options(groups)
    batches(dest, "return", items)
    save(
        dest / "lists.json",
        {
            "proposals": sha(path),
            "source": meta,
            "observations": len(texts),
            "distinct_returns": len(items),
        },
    )
    print(len(items))


def fresh(dest):
    locked = load(D / "lists.json")
    if sha(dest / "proposals.json") != locked["proposals"]:
        raise ValueError("changed test candidates")
    groups = load(dest / "proposals.json")
    inputs, meta = embeddings(dest, "new", prompts())
    if meta != locked["source"] or set(groups) != set(map(digest, inputs)):
        raise ValueError("changed test inputs")
    cache, manifest = embeddings(dest, "return", options(groups))
    lock = snapshot(inputs, cache, groups)
    lock["batches"] = manifest
    return inputs, cache, groups, lock


if __name__ == "__main__":
    cmd = sys.argv[1]
    root, dest = map(Path, sys.argv[2:])
    if cmd == "sources":
        batches(dest, "new", prompts())
    elif cmd == "prepare":
        prepare(root, dest)
    elif cmd == "freeze":
        save(dest / "new-lock.json", fresh(dest)[-1])
    else:
        raise ValueError(cmd)
