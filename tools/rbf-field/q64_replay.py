"""Offline Q64 replay. Raw Cloudflare outputs live in the separate input kit."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import q64_delivery
import q64_edit
import q64_failures
import q64_ledger
import q64_reader
import q64_run
import q64_score
import torch
from q53_data import load, save, sha
from q64_panel import ROOT, prepare
from q64_recount import recount


def same(folder, *names):
    for name in names:
        if sha(folder / (name + ".json")) != sha(ROOT / (name + ".json")):
            raise ValueError(f"Q64 {name} mismatch")


def restore(folder, kit, tag):
    """Recover exactly the requested array for each ordered batch."""
    for p in folder.glob(tag + "[0-9]*.json"):
        source = kit / "vectors" / p.with_suffix(".f32").name
        if not source.is_file() or source.stat().st_size != 4096 * len(load(p)):
            raise ValueError("invalid vector file: " + source.name)
        shutil.copyfile(source, folder / source.name)


def run(folder, kit=None):
    prepare(folder)
    same(folder, "design")
    q64_edit.prepare(folder)
    if kit:
        weights = kit / "weights"
        q64_reader.train(kit / "q63", weights, folder / "router.json")
        same(folder, "router")
        restore(folder, kit, "source")
        q64_run.propose(folder, weights)
        same(folder, "menu", "captions", "lists")
        restore(folder, kit, "keys")
        q64_run.choose(folder, weights)
        same(folder, "picks", "choices")
        restore(folder, kit, "extra")
        q64_delivery.deliver(folder, weights)
        same(folder, "delivery")
        restore(folder, kit, "edit")
        q64_edit.score(folder, weights)
        same(folder, "edit-picks", "edit")
    else:
        for f in ("menu", "captions", "lists", "picks", "choices"):
            shutil.copyfile(ROOT / (f + ".json"), folder / (f + ".json"))
        shutil.copyfile(ROOT / "edit-picks.json", folder / "edit-picks.json")
        q64_edit.count(folder, load(ROOT / "edit.json")["data"])
        same(folder, "edit")
    summary = q64_score.summarize(folder)
    q64_failures.diagnostics(folder)
    save(folder / "ledger.json", q64_ledger.benchmark())
    save(folder / "recount.json", recount(folder))
    same(folder, "results", "ledger", "recount", "diagnostics")
    return {
        "numerical": bool(kit),
        "passed_replay": True,
        "primary_pass": summary["primary_pass"],
        "criteria": summary["gates"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    with TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp), args.private)))
