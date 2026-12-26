"""Retrain the Q54 generator on historical English. No Q55 test vectors."""

import sys
from pathlib import Path

import numpy as np
import torch
from q53_data import load, save, sha
from q53_follow import read as history
from q54_data import TEST, D, read
from q54_decoder import fit, tokens


def archive(old, prior):
    bank = history(old)
    for name in ("train", *TEST):
        bank.update(read(prior, name))
    for name in ("transfer", "ledger"):
        for tag, (a, b) in load(D / (name + ".json"))["inputs"].items():
            f = prior / (tag + ".json")
            if sha(f) != a or sha(f.with_suffix(".f32")) != b:
                raise ValueError("historical data mismatch")
            bank.update(
                zip(
                    load(f),
                    np.fromfile(f.with_suffix(".f32"), "<f4").reshape(-1, 1024),
                    strict=True,
                )
            )
    return {s: bank[s] for s in sorted(bank) if 3 <= len(tokens(s)) <= 39}


def run(old, prior, root):
    torch.set_num_threads(1)
    bank = archive(old, prior)
    save(root / "language.json", list(bank))
    print(len(bank), sha(root / "language.json"), flush=True)
    fit(list(bank), np.stack(list(bank.values())), root / "language.npz")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
