"""Offline public replay and private Cloudflare CLS replay for Q64b."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import q64b_ablate
import q64b_analysis
import q64b_delivery
import q64b_run
import q64b_score
import q64b_sign
import q64b_stress
import torch
from q53_data import load, save, sha
from q64_replay import restore
from q64b_panel import ROOT, inventory, prepare


def check(folder, *names):
    for name in names:
        if sha(folder / (name + ".json")) != sha(ROOT / (name + ".json")):
            raise ValueError("Q64b drift in " + name)


def run(folder, kit=None):
    inventory(folder)
    prepare(folder)
    check(folder, "inventory", "design")
    if kit:
        training = kit / "q64"
        weights = kit / "weights"
        save(folder / "fit.json", q64b_sign.fit(training))
        if sha(folder / "fit.json") != load(ROOT / "polarity.json")["sha256"]:
            raise ValueError("Q64b private fit drift")
        for tag in ("source", "span"):
            restore(folder, kit, tag)
        q64b_run.propose(folder, weights)
        check(folder, "menu", "captions", "lists")
        restore(folder, kit, "keys")
        q64b_run.choose(folder, weights)
        check(folder, "picks", "matched", "choices")
        save(folder / "controls.json", q64b_ablate.choose(folder, training, weights))
        check(folder, "controls")
        restore(folder, kit, "extra")
        q64b_delivery.deliver(folder, weights)
        check(folder, "delivery")
    else:
        for name in (
            "menu",
            "captions",
            "lists",
            "picks",
            "matched",
            "choices",
            "controls",
        ):
            shutil.copyfile(ROOT / (name + ".json"), folder / (name + ".json"))
    result = q64b_score.summarize(folder)
    q64b_analysis.analyze(folder)
    save(folder / "stress.json", q64b_stress.run())
    check(folder, "results", "recount", "analysis", "stress")
    return {
        "passed_replay": True,
        "numerical": bool(kit),
        "vector_pass": result["vector_pass"],
        "source_pass": result["source_pass"],
        "replication": result["replication"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    with TemporaryDirectory() as d:
        print(json.dumps(run(Path(d), args.private)))
