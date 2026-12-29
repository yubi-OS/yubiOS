"""Replay Q65b from public decisions or a private archive of raw CLS batches."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import torch

import q65_reader
import q65_run
import q65b_panel
import q65b_reader
import ssm_weights
from q53_data import load, save, sha
from q64_replay import restore
from q65_delivery import deliver
from q65_diagnostics import diagnostics
from q65_replay import gates
from q65_score import score

TRIAL = q65_run.Q65B
ROOT = TRIAL.root


def check(folder, *names):
    for name in names:
        if sha(folder / name) != sha(ROOT / name):
            raise ValueError("Q65b replay drift in " + name)


def prepare(folder, history=None):
    """Verify both checkpoints and rebuild the panel, cuts and input order."""
    base = q65_run.DEFAULT.root
    fit = load(ROOT / "fit.json")
    prior = load(base / "fit.json")
    if (
        sha(base / "q65.npz") != prior["model"]
        or sha(Path(q65_reader.__file__)) != prior["reader"]
        or fit["base"] != prior["model"]
        or sha(ROOT / "q65b.npz") != fit["model"]
        or sha(Path(q65b_reader.__file__)) != fit["reader"]
    ):
        raise ValueError("Q65b base or specialist changed")
    shutil.copyfile(base / "q65.npz", folder / "q65.npz")
    if history is not None:
        q65b_reader.train(history, folder)
        check(folder, "q65b.npz", "fit.json")
    else:
        shutil.copyfile(ROOT / "q65b.npz", folder / "q65b.npz")
    q65b_panel.inventory(folder)
    q65b_panel.prepare(folder)
    check(folder, "inventory.json", "panel.json", "design.json")


def run(folder, kit=None, history=None):
    prepare(folder, history)
    if kit is not None:
        weights = folder / "weights"
        ssm_weights.install(weights, replay=True)
        shutil.copyfile(folder / "q65b.npz", weights / "q65b.npz")
        for tag in ("source", "span"):
            restore(folder, kit, tag)
        q65_run.propose(folder, weights, trial=TRIAL)
        check(folder, "menu.json", "captions.json", "lists.json")
        restore(folder, kit, "keys")
        q65_run.choose(folder, weights, trial=TRIAL)
        check(folder, "choices.json", "picks.json")
        restore(folder, kit, "extra")
        delivery = deliver(folder, weights, trial=TRIAL)
        check(folder, "delivery.json")
    else:
        for name in ("menu", "captions", "lists", "choices", "picks"):
            shutil.copyfile(ROOT / f"{name}.json", folder / f"{name}.json")
        delivery = load(ROOT / "delivery.json")
    choices = load(folder / "choices.json")
    if (
        choices["fit"] != sha(ROOT / "fit.json")
        or choices["model"] != sha(folder / "q65.npz")
        or choices["code"] != sha(Path(q65b_reader.__file__))
    ):
        raise ValueError("Q65b choices refer to a different model")
    result = score(folder, trial=TRIAL)
    diagnostics(folder, trial=TRIAL)
    decisions = gates(result, delivery, trial=TRIAL)
    save(folder / "gates.json", decisions)
    check(folder, "results.json", "recount.json", "diagnostics.json", "gates.json")
    return {
        "reproduced": True,
        "numerical": kit is not None,
        "refit": history is not None,
        "gates": decisions,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, help="Extracted Q65b CLS archive")
    parser.add_argument(
        "--history",
        type=Path,
        help="Refit the specialist using package62, package63, package64 and package64b",
    )
    args = parser.parse_args()
    torch.set_num_threads(1)
    with TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp), args.private, args.history)))
