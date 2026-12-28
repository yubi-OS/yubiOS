"""Offline public checks, with an optional raw-vector reconstruction from a private cache."""

import argparse
import shutil
import tempfile
from pathlib import Path

import torch
from nexus_blind import propose
from nexus_field import digest, load
from nexus_replay import compare, require
from powers_return import finish
from turn_direct import verify
from turn_field import report
from turn_followup import evaluate as followup
from turn_followup import verify_gate
from turn_read import ROOT
from turn_results import evaluate
from turn_return import report as transport
from turn_run import choose, probes, source
from turn_workflow import live, replay


def compact():
    compare(report(), load(ROOT / "field.json"), "field controls")
    compare(replay(ROOT), load(ROOT / "workflow.json")["conditional"], "workflow")
    r = ROOT / "relative"
    compare(followup(r), load(r / "results.json"), "targeted follow-up")
    print(
        "Verified prior controls, caption decisions, conditional judgments, intervals and both sets of returns."
    )


def raw(cache):
    weights = cache / "weights"
    torch.set_num_threads(1)
    for tag, public in [("first", ROOT), ("second", ROOT / "relative")]:
        second = tag == "second"
        with tempfile.TemporaryDirectory() as workspace:
            folder = Path(workspace)
            for file in (cache / tag).glob("*.f32"):
                shutil.copyfile(file, folder / file.name)
            for name in ("audit.json", "panel.json"):
                shutil.copyfile(public / name, folder / name)
            source(folder)
            propose(weights, folder)
            # The first relative batch is used only in the later pilot.
            probes(folder)
            choose(weights, folder, relative=second)
            finish(weights, folder)
            compare(
                transport(weights, folder, pilot=not second),
                load(public / "transport.json"),
                "return controls",
            )
            common = [
                "lists",
                "rank",
                "capture",
                "head",
                "selected",
                "cycle-lock",
                "received",
                "delivery-lock",
            ]
            for name in common + (["probe-lock", "routes"] if second else []):
                file = name + ".json"
                require(
                    digest(folder / file) == digest(public / file), tag + " " + file
                )
            if second:
                compare(
                    verify_gate(folder), load(public / "direct.json"), "probe contrast"
                )
            else:
                compare(evaluate(folder), load(public / "results.json"), "controls")
                compare(
                    verify(folder, weights),
                    load(public / "direct.json"),
                    "independent arithmetic",
                )
                compare(
                    live(weights, folder),
                    load(public / "workflow.json")["runtime"],
                    "two-vector judgment",
                )
            print(
                "Rebuilt "
                + tag
                + " panel from archived float32 arrays and frozen weights."
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--private", type=Path, help="directory containing weights, first and second"
    )
    args = parser.parse_args()
    if args.private:
        raw(args.private)
    compact()
