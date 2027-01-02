"""Regenerate Q65 outcomes from public choices or the private raw CLS archive."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import q65_panel
import q65_reader
import q65_replica
import q65_run
import ssm_weights
import torch
from q53_data import load, save, sha
from q64_replay import restore
from q65_controls import run as controls
from q65_delivery import deliver, journal_result
from q65_diagnostics import diagnostics
from q65_panel import ROOT
from q65_score import score


def gates(results, delivery, *, guarded=False, trial=q65_run.DEFAULT):
    decisions = {
        name: bool(results[name]) and all(results[name].values())
        for name in ("vector", "preservation", "source")
    }
    expected = {}
    for family in q65_panel.FAMILIES:
        v = delivery["vector"][family]
        expected[family + "_nine"] = v["nine"]["g5_exact"] > v["stock"]["g5_exact"]
        expected[family + "_wide"] = v[trial.target]["g5_exact"] > max(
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
        or runtime["reports"]
        != sum(
            load(q65_run.archive("inventory.json", guarded, trial=trial))[
                "counts"
            ].values()
        )
        or any(runtime[a] != singles for a in ("stock", "nine", trial.target))
        or delivery["journal_regression"]
        != journal_result(load(ROOT.parent / "q64/ledger.json"), trial)
    ):
        raise ValueError("incomplete or inconsistent Q65 delivery")
    decisions["delivery"] = all(expected.values())
    decisions["joint"] = all(decisions.values())
    return decisions


def check(folder, *names, guarded=False):
    for name in names:
        if sha(folder / name) != sha(q65_run.archive(name, guarded)):
            raise ValueError("Q65 replay drift in " + name)


def run(folder, kit=None, history=None, *, guarded=False):
    panel = q65_replica if guarded else q65_panel
    panel.inventory(folder)
    q65_panel.prepare(folder, guarded=guarded)
    check(folder, "inventory.json", "panel.json", "design.json", guarded=guarded)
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
        q65_run.propose(folder, weights, guarded=guarded)
        check(folder, "menu.json", "captions.json", "lists.json", guarded=guarded)
        restore(folder, kit, "keys")
        q65_run.choose(folder, weights, guarded=guarded)
        check(folder, "choices.json", "picks.json", guarded=guarded)
        restore(folder, kit, "extra")
        delivery = deliver(folder, weights, guarded=guarded)
        if guarded:
            from q65_comparison import compare

            compare(folder, weights)
        else:
            controls(folder, weights)
        check(folder, "controls.json", guarded=guarded)
        check(folder, "delivery.json", guarded=guarded)
        # The additional source safeguard is outside the registered decisions.
        from q65_scope_check import live

        save(folder / "scope-live.json", live(folder, weights))
        check(folder, "scope-live.json", guarded=guarded)
    else:
        for name in ("menu", "captions", "lists", "choices", "picks"):
            shutil.copyfile(
                q65_run.archive(name + ".json", guarded), folder / (name + ".json")
            )
        delivery = load(q65_run.archive("delivery.json", guarded))
    result = score(folder, guarded=guarded)
    diagnostics(folder, guarded=guarded)
    save(folder / "gates.json", gates(result, delivery, guarded=guarded))
    check(
        folder,
        "results.json",
        "recount.json",
        "diagnostics.json",
        "gates.json",
        guarded=guarded,
    )
    return {
        "reproduced": True,
        "numerical": bool(kit),
        "refit": bool(history),
        "gates": gates(result, delivery, guarded=guarded),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, help="Extracted Q65 CLS archive")
    parser.add_argument(
        "--history",
        type=Path,
        help="Directory with package62, package63, package64 and package64b",
    )
    parser.add_argument(
        "--guarded", action="store_true", help="Replay the separate follow-up panel"
    )
    args = parser.parse_args()
    torch.set_num_threads(1)
    with TemporaryDirectory() as tmp:
        print(
            json.dumps(run(Path(tmp), args.private, args.history, guarded=args.guarded))
        )
