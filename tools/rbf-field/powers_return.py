"""Seal both decisions and re-decode their selected texts through frozen Q56."""

import sys
from pathlib import Path

import numpy as np
import ssm
import torch
from nexus_blind import Offline, prep
from nexus_capture import check_lock
from powers_read import ARMS, readout
from q53_data import load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator
from q56v_acquire import verify
from q56v_mutex import choose_one
from q57_cache import stream


def select(weights, root):
    check_lock(root)
    verify(weights)
    _, groups, bank, _ = prep(root)
    obs, choices, _, _ = readout(root)
    gen = Generator(weights)
    selected = {}
    for i, o in enumerate(obs):
        k = o["key"]
        selected[k] = {
            tag: groups[k]["options"][int(choices[tag][i])]["text"] for tag in ARMS
        }
    inputs = sorted(
        {s for pair in selected.values() for s in pair.values()}, key=digest
    )
    regeneration = {s: gen.propose(bank[s]) for s in inputs}
    missing = sorted(
        {o["text"] for g in regeneration.values() for o in g["options"]} - bank.keys(),
        key=digest,
    )
    if missing:
        batches(root, "cycle", missing)
    save(root / "selected.json", selected)
    save(
        root / "cycle-lock.json",
        {
            "rank": sha(root / "rank.json"),
            "capture": sha(root / "capture.json"),
            "selected": sha(root / "selected.json"),
            "unique": len(inputs),
            "missing": len(missing),
            "keys": digest("\n".join(missing)),
        },
    )


def finish(weights, root):
    lock = load(root / "cycle-lock.json")
    check_lock(root)
    for name in ("rank", "capture", "selected"):
        if lock[name] != sha(root / (name + ".json")):
            raise ValueError(name + " drift")
    _, _, bank, _ = prep(root)
    extra, cache = stream(root, "cycle") if lock["missing"] else ({}, {})
    if lock["keys"] != digest("\n".join(extra)):
        raise ValueError("extra keys")
    bank.update(extra)
    selected = load(root / "selected.json")
    inputs = sorted(
        {s for pair in selected.values() for s in pair.values()}, key=digest
    )
    model = verify(weights)
    gen = Generator(weights)
    out = {}
    for caption in inputs:
        x = bank[caption]
        result = ssm.decode(x, gen, Offline(bank), selector=model)
        if result["verified"] or result["route"] != "event":
            raise ValueError("unexpected return route")
        vectors = np.stack([bank[o["text"]] for o in result["options"]])
        p = choose_one(model, x, result, vectors)
        item = result["selected"]
        if item["index"] != p["q56"]:
            raise ArithmeticError("selector mismatch")
        out[caption] = {"text": item["caption"], "gap": p["gap"]}
    save(root / "received.json", out)
    save(
        root / "delivery-lock.json",
        {
            "cycle": sha(root / "cycle-lock.json"),
            "keys": cache,
            "received": sha(root / "received.json"),
        },
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    mode, weights, root = sys.argv[1:]
    {"select": select, "finish": finish}[mode](Path(weights), Path(root))
