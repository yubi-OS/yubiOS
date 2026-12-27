"""Prepare the frozen lists from single inputs before re-embedding candidates."""

import sys
from pathlib import Path
from collections import Counter

import torch
from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import Generator
from q55_data import batches
from q56v_acquire import returns, verify
from q57_cache import stream, rank
from q58_data import inventory, PREV, D


def prepare(weights, root):
    torch.set_num_threads(1)
    inventory(root)
    verify(weights)
    if sha(root / "fit.json") != load(PREV / "seal.json")["files"]["fit.json"]:
        raise ValueError("changed Q57 fit")
    src, meta = stream(root, "source")
    _, notes = stream(root, "window")
    gen = Generator(weights)
    groups = {digest(t): gen.propose(x) for t, x in src.items()}
    save(root / "proposals.json", groups)
    strings = returns(groups)
    batches(root, "feedback", strings)
    out = {
        "design": sha(root / "design.json"),
        "source": meta,
        "window": notes,
        "weights": sha(weights / "direction.npz"),
        "proposals": sha(root / "proposals.json"),
        "options": sum(len(g["options"]) for g in groups.values()),
        "strings": len(strings),
        "routes": dict(Counter(g["route"] for g in groups.values())),
    }
    save(root / "lists.json", out)
    print(out["routes"], out["options"], len(strings))
    if (D / "lists.json").exists() and load(D / "lists.json") != out:
        raise ValueError("proposal drift")


if __name__ == "__main__":
    {"prepare": prepare, "rank": rank}[sys.argv[1]](*map(Path, sys.argv[2:]))
