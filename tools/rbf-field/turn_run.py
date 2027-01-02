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
from q57_cache import stream
from turn_read import ARMS, readout
from turn_relative import keys
from turn_select import mirrors


def source(root):
    panel = load(root / "panel.json")
    if sha(root / "panel.json") != load(root / "audit.json")["sha256"]:
        raise ValueError("panel drift")
    batches(root, "source", sorted({r["text"] for r in panel}, key=digest))


def probes(root):
    groups = load(root / "proposals.json")
    terms = sorted(
        {s for g in groups.values() for s in keys(g["options"][0]["frame"])}, key=digest
    )
    batches(root, "relative", terms)
    save(
        root / "probe-lock.json",
        {"count": len(terms), "sha256": digest("\n".join(terms))},
    )


def select(weights, root, *, relative=False):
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
    extra_receipts = {}
    if relative:
        aux, meta = stream(root, "relative")
        order = sorted(
            {s for g in groups.values() for s in keys(g["options"][0]["frame"])},
            key=digest,
        )
        if list(aux) != order or load(root / "probe-lock.json") != {
            "count": len(order),
            "sha256": digest("\n".join(order)),
        }:
            raise ValueError("relative key drift")
        if set(aux).intersection(src):
            raise ValueError("probe identical to source")
        conditional = ssm._selector("relative", weights)
        augmented = Offline({**bank, **aux})
        routed = {}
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
        if relative:
            result = ssm.decode(by_key[k], gen, augmented, selector=conditional)
            if result["verified"] or result["options"] != groups[k]["options"]:
                raise ValueError("relative decision drift")
            selected[k]["relative"] = result["selected"]["caption"]
            routed[k] = result["selected"]["relative_used"]
    if relative:
        save(root / "routes.json", routed)
        extra_receipts = {
            "probes": meta,
            "routes": sha(root / "routes.json"),
            "probe-lock": sha(root / "probe-lock.json"),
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
            **extra_receipts,
        },
    )


def choose(weights, root, *, relative=False):
    rank(weights, root)
    capture(root, weights)
    select(weights, root, relative=relative)


if __name__ == "__main__":
    torch.set_num_threads(1)
    action, folder, directory = sys.argv[1:]
    root = Path(directory)
    if action == "source":
        source(root)
    elif action == "probes":
        probes(root)
    elif action == "relative":
        choose(Path(folder), root, relative=True)
    else:
        {"propose": propose, "choose": choose, "finish": finish}[action](
            Path(folder), root
        )
