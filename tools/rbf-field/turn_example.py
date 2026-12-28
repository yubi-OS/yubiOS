"""Materialize one offline CLI example from the private second-panel capture."""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

import numpy as np
import torch
from nexus_blind import prep, propose
from nexus_field import digest, digest_text, load
from nexus_replay import require
from q57_cache import stream
from turn_read import ROOT
from turn_relative import keys
from turn_run import probes, source
from turn_select import mirrors


def export(cache, output, case):
    public = ROOT / "relative"
    rows = load(public / "panel.json")
    candidates = [r for r in rows if r["id"] == case]
    if len(candidates) != 1:
        raise ValueError("choose relative-000 through relative-255")
    text = candidates[0]["text"]
    torch.set_num_threads(1)
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        for path in (cache / "second").glob("*.f32"):
            shutil.copyfile(path, folder / path.name)
        for name in ("panel.json", "audit.json"):
            shutil.copyfile(public / name, folder / name)
        source(folder)
        propose(cache / "weights", folder)
        require(
            digest(folder / "lists.json") == digest(public / "lists.json"),
            "proposal drift",
        )
        probes(folder)
        src, groups, bank, meta = prep(folder)
        rank = load(public / "rank.json")
        require(all(rank[k] == v for k, v in meta.items()), "cache drift")
        extra, lock = stream(folder, "relative")
        require(lock == load(public / "cycle-lock.json")["probes"], "probe drift")
        bank.update(extra)
        group = groups[digest_text(text)]
        opts = group["options"]
        names = [o["text"] for o in opts] + mirrors(group)[1:] + keys(opts[0]["frame"])
        if len(set(names)) != 16 or text in names:
            raise ValueError("expected 16 distinct generated keys")
        output.mkdir(parents=True, exist_ok=False)
        (output / "cache.json").write_text(json.dumps(names) + "\n")
        np.stack([bank[k] for k in names]).astype("<f4").tofile(output / "cache.f32")
        src[text].astype("<f4").tofile(output / "source.f32")
        print(case, text)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cache", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--case", default="relative-033")
    args = cli.parse_args()
    export(args.cache, args.output, args.case)
