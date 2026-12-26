"""Check hashes and store choices before joining any outcomes."""

import sys
from pathlib import Path

import numpy as np
from q53_data import HERE, load, save, sha
from q55_freeze import digest
from q55_generate import select
from q56_acquire import fresh
from q56_lock import D, check, history
from q56_select import Selector

MODES = ("q56", "no_voice", "unsigned", "inverted", "unprotected")


def choose(model, src, cache, groups):
    bank = {digest(t): v for t, v in src.items()}
    picks = {}
    for key, g in sorted(groups.items()):
        row = bank[key]
        vectors = np.stack([cache[o["text"]] for o in g["options"]])
        cosine = select(row, g, vectors)
        arms = {mode: model.select(row, g, vectors, mode=mode) for mode in MODES}
        if arms["unsigned"]["index"] != cosine["index"]:
            raise ValueError("unsigned control changed a ranking")
        picks[key] = {
            "first": 0,
            "cosine": cosine["index"],
            **{m: a["index"] for m, a in arms.items()},
        }
    return picks


def verify_fit(dest):
    fit = load(D / "fit.json")
    for base, key in [(HERE, "code"), (D, "inputs")]:
        for name, h in fit[key].items():
            if sha(base / name) != h:
                raise ValueError(name)
    if sha(dest / "direction.npz") != fit["direction"]:
        raise ValueError("changed selector")
    return Selector(dest)


def rank(old, prior, previous, dest):
    model = verify_fit(dest)
    *_, src, cache, groups = history(old, prior, previous)
    check(previous, src, cache, groups, D / "history.json")
    new, feedback, latest, lock = fresh(dest)
    if lock != load(D / "new-lock.json") or set(latest) & set(groups):
        raise ValueError("changed validation or reused input")
    choices = choose(model, src, cache, groups)
    choices.update(choose(model, new, feedback, latest))
    save(dest / "choices.json", choices)
    print("Sealed", len(choices), sha(dest / "choices.json"))


if __name__ == "__main__":
    rank(*map(Path, sys.argv[1:]))
