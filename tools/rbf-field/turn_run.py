"""Label-free projection, CLI consistency and delivery lock for the Turn panel."""

import sys
from pathlib import Path

import numpy as np
import ssm
import torch
from nexus_blind import Offline, prep, propose, rank
from nexus_capture import capture, check_lock
from powers_return import finish
from q53_data import load, save, sha
from q54_decoder import unit
from q55_data import batches
from q55_frames import PEOPLE
from q55_freeze import digest
from q55b_generate import Generator
from q56_select import WEIGHT
from q56v_acquire import verify
from turn_read import ARMS, readout
from turn_select import mirrors


def source(root):
    panel = load(root / "panel.json")
    if sha(root / "panel.json") != load(root / "audit.json")["sha256"]:
        raise ValueError("panel drift")
    batches(root, "source", sorted({r["text"] for r in panel}, key=digest))


def select(weights, root):
    """Freeze before joining labels. Model sees only one CLS row and a generated cache."""
    verify(weights)
    check_lock(root)
    src, groups, bank, _ = prep(root)
    by_key = {digest(t): v for t, v in src.items()}
    reader = ssm._selector("projected", weights)
    offline = Offline(bank)
    gen = Generator(weights)
    obs = load(root / "observations.json")
    heads, delivered = [], []
    for o in obs:
        key = o["key"]
        x = by_key[key]
        g = groups[key]
        options = g["options"]
        result = ssm.decode(x, gen, offline, selector=reader)
        item = result["selected"]
        if (
            result["verified"]
            or result["options"] != options
            or item["selector"] != "projected"
        ):
            raise ValueError("runtime proposal drift")
        delivered.append(item)
        voice = reader.evidence(x)[0]
        frame = options[0]["frame"]
        i, j = [PEOPLE.index(frame[k]) for k in ("actor", "recipient")]
        axes = reader.axes[:, :, i] - reader.axes[:, :, j]
        names = [r["text"] for r in options] + mirrors(g)[1:]
        points = np.vstack(
            (unit(np.stack([x] + [bank[t] for t in names])), reader.mean)
        )
        heads.append((points @ axes.T) * np.array([WEIGHT, WEIGHT * voice]))
    np.savez_compressed(root / "head.npz", h=np.stack(heads))
    save(
        root / "head.json",
        {
            "capture": sha(root / "capture.json"),
            "matrix": sha(root / "head.npz"),
            "runtime": len(obs),
            "fallbacks": sum("fallback" in item for item in delivered),
        },
    )
    _, picks, gaps = readout(root)
    selected = {}
    for i, (o, item) in enumerate(zip(obs, delivered, strict=True)):
        k = o["key"]
        if item["index"] != picks["projected"][i] or (
            "fallback" not in item
            and abs(item["direction_gap"] - gaps["projected"][i]) > 1e-12
        ):
            raise ValueError("runtime projection mismatch")
        selected[k] = {
            tag: groups[k]["options"][int(picks[tag][i])]["text"] for tag in ARMS
        }
    inputs = sorted(
        {s for triple in selected.values() for s in triple.values()}, key=digest
    )
    missing = sorted(
        {o["text"] for s in inputs for o in gen.propose(bank[s])["options"]}
        - bank.keys(),
        key=digest,
    )
    if missing:
        batches(root, "cycle", missing)
    save(root / "selected.json", selected)
    save(
        root / "cycle-lock.json",
        {
            **{
                k: sha(root / (k + ".json"))
                for k in ("rank", "capture", "head", "selected")
            },
            "unique": len(inputs),
            "missing": len(missing),
            "keys": digest("\n".join(missing)),
        },
    )


def choose(weights, root):
    rank(weights, root)
    capture(root, weights)
    select(weights, root)


if __name__ == "__main__":
    torch.set_num_threads(1)
    action, folder, directory = sys.argv[1:]
    root = Path(directory)
    if action == "source":
        source(root)
    else:
        {"propose": propose, "choose": choose, "finish": finish}[action](
            Path(folder), root
        )
