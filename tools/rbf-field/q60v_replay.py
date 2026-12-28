"""Offline public and optional private replay of the independent Q60 validation."""

import argparse
import shutil
import tempfile
from pathlib import Path

import q60v_audit
import q60v_changes
import q60v_fit
import q60v_panel
import q60v_run
import q60v_runtime
import q60v_score
import q60v_split
import torch
from nexus_replay import compare
from q53_data import load, sha
from q60v_panel import ROOT


def check_public(root=ROOT):
    def check(name, actual):
        compare(actual, load(root / (name + ".json")), name)

    with tempfile.TemporaryDirectory() as directory:
        check("audit", q60v_panel.prepare(Path(directory)))
    audit = q60v_audit.report(root)
    check("independent", audit)
    check("results", q60v_score.evaluate(root, audit))
    check("split", q60v_split.report(root))
    crossed = load(root / "counterfactual.json")
    check("changes", q60v_changes.score(root, crossed))
    print("Public validation passed: design, eight arms, dyad tests and split recovery")


def check_private(raw, folder):
    """Rebuild from source, candidate and training arrays in a disposable workspace."""
    for prefix in ("source", "feedback"):
        for f in (raw / "validation").glob(prefix + "*.f32"):
            shutil.copyfile(f, folder / f.name)
    q60v_fit.freeze(raw, folder)
    q60v_panel.prepare(folder)
    q60v_run.propose(raw, folder)
    q60v_run.choose(raw, folder)
    for name in ("fit", "audit", "panel", "lists", "menu", "choices", "selected"):
        filename = name + ".json"
        if sha(folder / filename) != sha(ROOT / filename):
            raise ValueError("validation drift " + name)
    compare(
        q60v_changes.cross(raw, folder),
        load(ROOT / "counterfactual.json"),
        "fixed menu",
    )
    compare(q60v_runtime.report(raw, folder), load(ROOT / "runtime.json"), "SSM decode")
    print(
        "Private validation passed: training, proposals, decisions and independent decoder"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, help="extracted validation inputs")
    args = parser.parse_args()
    torch.set_num_threads(1)
    check_public()
    if args.private:
        with tempfile.TemporaryDirectory() as scratch:
            check_private(args.private, Path(scratch))
