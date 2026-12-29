"""Regenerate Q65 outcomes from public choices or the private raw CLS archive."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import q65_panel
import q65_reader
import q65_run
import ssm_weights
import torch
from q53_data import load, save, sha
from q64_replay import restore
from q65_controls import run as controls
from q65_delivery import deliver
from q65_diagnostics import diagnostics
from q65_panel import ROOT
from q65_score import score


def gates(results, delivery):
    decisions = {
        name: all(results[name].values())
        for name in ("vector", "preservation", "source")
    }
    expected = {}
    for family in q65_panel.FAMILIES:
        v = delivery["vector"][family]
        expected[family + "_nine"] = v["nine"]["g5_exact"] > v["stock"]["g5_exact"]
        expected[family + "_wide"] = v["q65"]["g5_exact"] > max(
            v[a]["g5_exact"] for a in ("stock", "q56")
        )
    runtime = delivery["runtime"]
    counts = results["counts"]
    singles = sum(
        counts[k]["whole"]["stock"]["returned"]
        for k in (
            *q65_panel.FAMILIES,
            *(f + "_clean" for f in q65_panel.FAMILIES),
            "single",
            "open",
        )
    )
    if (
        delivery["passive"] != expected
        or runtime["reports"] != sum(load(ROOT / "inventory.json")["counts"].values())
        or any(runtime[a] != singles for a in ("stock", "nine", "q65"))
        or delivery["journal_regression"] != load(ROOT.parent / "q64/ledger.json")
    ):
        raise ValueError("incomplete or inconsistent Q65 delivery")
    decisions["delivery"] = all(expected.values())
    decisions["joint"] = all(decisions.values())
    return decisions


def check(folder, *names):
    for name in names:
        if sha(folder / name) != sha(ROOT / name):
            raise ValueError("Q65 replay drift in " + name)


def run(folder, kit=None, history=None):
    q65_panel.inventory(folder)
    q65_panel.prepare(folder)
    check(folder, "inventory.json", "panel.json", "design.json")
    if (
        sha(ROOT / "q65.npz") != load(ROOT / "fit.json")["model"]
        or sha(Path(q65_reader.__file__)) != load(ROOT / "fit.json")["reader"]
    ):
        raise ValueError("Q65 model changed")
    if history:
        q65_reader.train(history, folder)
        check(folder, "q65.npz", "fit.json")
    else:
        shutil.copyfile(ROOT / "q65.npz", folder / "q65.npz")
    if kit:
        weights = folder / "weights"
        ssm_weights.install(weights, replay=True)
        for tag in ("source", "span"):
            restore(folder, kit, tag)
        q65_run.propose(folder, weights)
        check(folder, "menu.json", "captions.json", "lists.json")
        restore(folder, kit, "keys")
        q65_run.choose(folder, weights)
        check(folder, "choices.json", "picks.json")
        restore(folder, kit, "extra")
        delivery = deliver(folder, weights)
        controls(folder, weights)
        check(folder, "controls.json")
        check(folder, "delivery.json")
    else:
        for name in ("menu", "captions", "lists", "choices", "picks"):
            shutil.copyfile(ROOT / (name + ".json"), folder / (name + ".json"))
        delivery = load(ROOT / "delivery.json")
    result = score(folder)
    diagnostics(folder)
    save(folder / "gates.json", gates(result, delivery))
    check(folder, "results.json", "recount.json", "diagnostics.json", "gates.json")
    return {
        "reproduced": True,
        "numerical": bool(kit),
        "refit": bool(history),
        "gates": gates(result, delivery),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, help="Extracted Q65 CLS archive")
    parser.add_argument(
        "--history",
        type=Path,
        help="Directory with package62, package63, package64 and package64b",
    )
    args = parser.parse_args()
    torch.set_num_threads(1)
    with TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp), args.private, args.history)))
