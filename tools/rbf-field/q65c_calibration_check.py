"""After sealing, isolate the effect of clean verb calibration on the same menus."""

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from q53_data import load, sha
from q55_freeze import digest
from q57_cache import stream
from q65_run import FINAL
from q65_score import record
from q65c_mechanism import _compare, _values
from q65c_reader import Reader
from q65c_replay import fingerprints


def verified_inputs(archive):
    import shutil
    from tempfile import TemporaryDirectory

    from q65c_calibrate import _example_block
    from ssm_weights import install

    archive = Path(archive)
    fingerprints(archive, FINAL.root)
    calibration = load(FINAL.root / "calibration.json")
    _example_block(archive, FINAL.root, calibration["base"], calibration["specialist"])
    with TemporaryDirectory() as tmp:
        kit = Path(tmp)
        for name in ("choices", "picks", "lists", "menu", "captions", "cuts", "panel"):
            shutil.copyfile(archive / (name + ".json"), kit / (name + ".json"))
        for name in ("design", "inventory"):
            shutil.copyfile(FINAL.root / (name + ".json"), kit / (name + ".json"))
        (kit / "frozen").mkdir()
        shutil.copyfile(archive / "lists.json", kit / "frozen/lists.json")
        rows, bank = record(kit, trial=FINAL)
        weights = kit / "weights"
        install(weights, replay=True)
        reader = Reader(weights, FINAL.root.parents[1] / "q65/q65.npz")
    kit = archive
    captions = load(kit / "captions.json")
    menus = load(kit / "menu.json")
    if (kit / "vectors").exists():
        # Restore only the ordered sources and keys. Never regenerate feedback.
        from q55_data import batches

        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            labels = sorted([r["text"] for r in rows], key=digest)
            for tag, strings in [("source", labels), ("keys", captions)]:
                batches(path, tag, strings)
                for block in path.glob(tag + "[0-9]*.json"):
                    f = block.with_suffix(".f32").name
                    shutil.copyfile(kit / "vectors" / f, path / f)
            source, _ = stream(path, "source")
            keys, hashes = stream(path, "keys")
    else:
        source, _ = stream(kit, "source")
        keys, hashes = stream(kit, "keys")
    if hashes != load(kit / "choices.json")["keys"] or list(keys) != captions:
        raise ValueError("changed feedback keys")
    from q65c_calibrate import __file__ as trainer

    if sha(trainer) != load(FINAL.root / "calibration.json")["trainer"]:
        raise ValueError("changed fitting code")
    return rows, bank, menus, captions, source, keys, reader


def check(archive):
    rows, bank, menus, captions, source, keys, reader = verified_inputs(archive)
    grouped = defaultdict(list)
    for r in rows:
        group = r["type"]
        if group not in ("request", "agenda", "single"):
            continue
        if r.get("view") == "clean":
            group += "_clean"
        text = r["text"]
        k = digest(text)
        offered = bank[k]["offered"]
        for width, arm in ((9, "nine"), (29, "q65c")):
            a = None
            b = bank[k]["frames"].get(arm)
            if offered:
                indices = menus[k][:width]
                opts = [
                    {"text": captions[j], "frame": f}
                    for j, f in zip(indices, offered[:width], strict=True)
                ]
                feedback = np.stack([keys[o["text"]] for o in opts])
                prev = reader.select(
                    source[text], {"route": "event", "options": opts}, feedback
                )
                a = prev["frame"]
                if not prev.get("low_competition", False) and a != b:
                    raise ValueError("change outside the low-competition branch")
            grouped[group, arm].append(
                (_values(r["facts"][0]), {"before": a, "after": b})
            )
    out = defaultdict(dict)
    for (group, arm), pairs in grouped.items():
        out[group][arm] = {"n": len(pairs), **_compare(pairs, "before", "after")}
    return dict(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    if check(args.kit) != load(FINAL.root / "changes.json"):
        raise ValueError("calibration recount drift")
    print("Calibrated and uncalibrated transitions reproduced")
