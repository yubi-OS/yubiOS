"""Repeat grouped model selection under development-only perturbations."""

import sys
from pathlib import Path

from q48_data import save
from q50_model import collect, train


def run(root):
    out = {}
    for kind in ("voice", "role", "event"):
        out[kind] = []
        for seed in range(50100, 50112):
            fit = train(collect(root, kind, seed), small=True)
            c = fit["candidate"]
            out[kind].append([seed, c, fit["reg"][c], *fit["cal"][c]])
    return out


if __name__ == "__main__":
    save(Path(sys.argv[2]), run(Path(sys.argv[1])))
