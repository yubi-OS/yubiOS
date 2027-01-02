"""Post-lock re-read of each distinct delivered caption using the two new selectors.

Re-embedding a generated caption may exactly match a regenerated key. This
checks stability of the chosen meaning. It cannot validate the initial guess.
"""

import json
import sys
from pathlib import Path

import numpy as np
import ssm
import torch
from nexus_blind import Offline, prep
from nexus_field import digest_text, load
from nexus_replay import require
from q54_decoder import unit
from q55b_generate import Generator, parse
from q56_select import ANCHOR
from q57_cache import stream
from turn_select import mirrors


def report(weights, root, *, pilot):
    src, groups, bank, _ = prep(root)
    extra, meta = stream(root, "relative")
    require(not set(src).intersection(extra), "source-probe collision")
    bank.update(extra)
    bank.update(stream(root, "cycle")[0])
    gen = Generator(weights)
    models = {k: ssm._selector(k, weights) for k in ("q56", "projected", "relative")}
    offline = Offline(bank)
    received = load(root / "received.json")
    stats = {"captions": len(received), "keys": meta}
    records = {}
    for tag, reader in models.items():
        misses = []
        anchors = matches = same = ok = 0
        frames = {}
        for caption, previous in received.items():
            row = bank[caption]
            result = ssm.decode(row, gen, offline, selector=reader)
            item = result["selected"]
            require(
                not result["verified"]
                and not item["verified"]
                and result["route"] == "event",
                "unsafe return",
            )
            if tag == "q56":
                require(item["caption"] == previous["text"], "frozen receiver drift")
            options = result["options"]
            cos = unit(np.stack([bank[o["text"]] for o in options])) @ unit(row)[0]
            anchored = cos.max() >= ANCHOR
            anchors += int(anchored)
            matches += int(not anchored and caption in mirrors(result))
            same += int(caption == item["caption"])
            ok += int(parse(caption) == item["frame"])
            frames[caption] = item["frame"]
            if parse(caption) != item["frame"]:
                misses.append(
                    {
                        "from": caption,
                        "to": item["caption"],
                        "mirror": caption in mirrors(result),
                        "best_cosine": float(cos.max()),
                        "reverse_cosine": float(cos[5]),
                    }
                )
        stats[tag] = {
            "anchored": anchors,
            "unanchored_in_mirrors": matches,
            "same_text": same,
            "same_frame": ok,
            "errors": misses,
        }
        records[tag] = frames
    rows = load(root / "panel.json")
    selected = load(root / "selected.json")
    for tag, frames in records.items():
        stats[tag]["facts_after"] = {
            arm: sum(
                frames[selected[digest_text(z["text"])][arm]] == z["gold"] for z in rows
            )
            for arm in next(iter(selected.values()))
        }
    if pilot:
        # This information was obtained after the first comparison and
        # informed the targeted study. It is not an independent validation.
        x = {digest_text(t): v for t, v in src.items()}
        raw = []
        for key, g in groups.items():
            matrix = np.stack([bank[o["text"]] for o in g["options"]])
            choice = models["relative"].select(x[key], g, matrix, embeddings=offline)
            raw.append((key, choice["frame"], choice["relative_used"]))
        truth = {
            digest_text(z["text"]): (z["gold"], i >= 256 and i % 4 == 1)
            for i, z in enumerate(rows)
        }
        stats["pilot"] = {}
        for name, test in (("relative", True), ("control", False)):
            data = [(f, truth[k][0], flag) for k, f, flag in raw if truth[k][1] == test]
            stats["pilot"][name] = {
                "n": len(data),
                "used": sum(flag for f, g, flag in data),
                "roles": sum(
                    (f["actor"], f["recipient"]) == (g["actor"], g["recipient"])
                    for f, g, _ in data
                ),
                "facts": sum(f == g for f, g, _ in data),
            }
    return stats


if __name__ == "__main__":
    torch.set_num_threads(1)
    weights, one, two = map(Path, sys.argv[1:])
    for root in [one, two]:
        stats = report(weights, root, pilot=root == one)
        (root / "transport.json").write_text(
            json.dumps(stats, indent=2, sort_keys=True, allow_nan=False) + "\n"
        )
