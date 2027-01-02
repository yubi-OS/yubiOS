"""Run the frozen Q56 and Q57 paths on new unpaired reports. No queries or labels."""

import sys
from pathlib import Path

import torch
from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import Generator
from q56v_acquire import verify
from q57_cache import stream
from q57_return import prepare
from q57_runtime import decode_pool
from q58_data import PREV, D

WAVES = ("test", "replica")
ARMS = {"bare": 0, "quarter": 4, "full": 16}


class Bank:
    def __init__(self, keys):
        self.keys = keys

    def get(self, strings):
        return {s: self.keys[s] for s in strings}


def blind(weights, root):
    torch.set_num_threads(1)
    generator = Generator(weights)
    selector = verify(weights)
    design = load(D / "design.json")
    lists = load(D / "lists.json")
    rank = load(root / "rank.json")
    src, s = stream(root, "source")
    notes, n = stream(root, "window")
    feedback, fb = stream(root, "feedback")
    if (
        design["worlds"] != sha(root / "worlds.json")
        or lists != load(root / "lists.json")
        or s != lists["source"]
        or n != lists["window"]
        or rank["feedback"] != fb
        or sha(root / "fit.json") != load(PREV / "seal.json")["files"]["fit.json"]
        or rank["picks"] != sha(root / "picks.json")
    ):
        raise ValueError("input drift")
    model = load(root / "fit.json")
    worlds = load(root / "worlds.json")
    groups = load(root / "proposals.json")
    picks = load(root / "picks.json")
    out = {}
    selected = []
    for wave in WAVES:
        out[wave] = []
        for rows in worlds[wave]:
            pool = {}
            inputs = [src[r["text"]] for r in rows]
            windows = [
                (notes[r["time"]], notes[r["cue"]]) if r["time"] else None for r in rows
            ]
            for arm, size in ARMS.items():
                result = decode_pool(
                    inputs,
                    generator,
                    selector,
                    Bank(feedback),
                    model,
                    budget=size,
                    request=windows.__getitem__,
                    anchors=notes,
                )
                if len(result["bought"]) != size:
                    raise ValueError("budget")
                for r, o in zip(rows, result["readings"], strict=True):
                    k = digest(r["text"])
                    choice = groups[k]["options"][o["index"]]
                    if (
                        o["verified"]
                        or o["baseline"] != picks[k]["q56"]
                        or choice["text"] != o["caption"]
                        or choice["frame"] != o["frame"]
                    ):
                        raise ValueError("rank drift")
                    if arm == "bare":
                        selected.append([r["text"], o["baseline"]])
                pool[arm] = result
            out[wave].append(pool)
    save(root / "blind.json", out)
    save(root / "selected.json", selected)
    seal = {
        k: sha(root / (k + ".json"))
        for k in (
            "lists",
            "rank",
            "fit",
            "blind",
            "selected",
            "picks",
            "proposals",
            "worlds",
            "questions",
        )
    }
    if seal["questions"] != design["queries"]:
        raise ValueError("query drift")
    save(root / "seal.json", seal)
    print(prepare(weights, root, selected))


if __name__ == "__main__":
    blind(*map(Path, sys.argv[1:]))
