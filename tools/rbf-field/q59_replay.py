"""Offline Q59 audit. The optional private path regenerates proposals and all scores."""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

import torch
from nexus_blind import propose
from nexus_replay import compare, require
from powers_return import finish
from q53_data import load, sha
from q59_controls import controls
from q59_direct import verify
from q59_fusion import ROOT, development, seal
from q59_information import price
from q59_joint import report
from q59_results import bridge, evaluate
from q59_transport import report as transport
from turn_run import choose, probes, source


def public():
    for name, actual in (
        ("results", evaluate(ROOT)),
        ("bridge", bridge(ROOT)),
        ("joint", json.loads(json.dumps(report()))),
        ("information", price()),
    ):
        compare(actual, load(ROOT / (name + ".json")), name)
        print("Checked", name)


def rebuild(cache, base):
    weights = cache / "weights"
    torch.set_num_threads(1)
    folders = []
    for tag, original in (
        ("first", ROOT.parent / "turn"),
        ("second", ROOT.parent / "turn/relative"),
        ("challenge", ROOT),
    ):
        folder = base / tag
        folder.mkdir()
        for path in (cache / tag).glob("*.f32"):
            shutil.copyfile(path, folder / path.name)
        for name in ("panel.json", "audit.json"):
            shutil.copyfile(original / name, folder / name)
        source(folder)
        propose(weights, folder)
        probes(folder)
        choose(weights, folder, relative=tag != "first")
        for name in ("rank", "head", "capture", "lists"):
            file = name + ".json"
            require(
                sha(folder / file) == sha(original / file),
                "matrix or list mismatch " + tag + "/" + file,
            )
        if tag != "challenge":
            require(
                sha(folder / "selected.json") == sha(original / "selected.json"),
                "training reader drift",
            )
            folders.append(folder)
    # No fit on challenge labels. Freeze decisions before rereading or evaluating.
    seal(weights, folders, folder)
    for name in ("selected", "cycle-lock", "probe-lock", "routes"):
        file = name + ".json"
        require(sha(folder / file) == sha(ROOT / file), "decision drift " + name)
    finish(weights, folder)
    for name in ("delivery-lock", "received"):
        file = name + ".json"
        require(sha(folder / file) == sha(ROOT / file), "return drift " + name)
    compare(
        verify(folder, weights, load(folder / "selected.json")),
        load(ROOT / "direct.json"),
        "direct",
    )
    compare(
        controls(folder, development(folders)), load(ROOT / "controls.json"), "controls"
    )
    compare(transport(folders, folder), load(ROOT / "transport.json"), "transport")
    print(
        "Reproduced all three vector panels, held-out captions, controls and returns."
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--private", type=Path, help="extracted ssm-q59-inputs.zip")
    args = cli.parse_args()
    if args.private:
        with tempfile.TemporaryDirectory() as tmp:
            rebuild(args.private, Path(tmp))
    public()
