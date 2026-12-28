"""Q60 blind selection and common return replay. No evaluation labels or pair index."""

import shutil
import sys
from pathlib import Path

import numpy as np
import ssm
import ssm_codec
import torch
from nexus_blind import Offline
from q53_data import load, save, sha
from q54_decoder import unit
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator
from q56_select import ANCHOR
from q56v_acquire import verify
from q57_cache import stream
from q60_acquire import expand, read, styles
from q60_head import margins, predict
from q60_selector import shuffled

ARMS = (
    "q56",
    "joint60",
    "cosine",
    "q56x",
    "joint60x",
    "role",
    "fields",
    "inverted",
    "shuffled",
    "grid",
    "gridx",
    "meanx",
)


def grid(x, options, bank):
    """An extra-cost control. Max or mean over four syntactic realizations per frame."""
    keys = unit(np.stack([bank[t] for o in options for t in styles(o["frame"])]))
    z = (keys @ unit(x)[0]).reshape(len(options), 4)
    return int(z[:9].max(1).argmax()), int(z.max(1).argmax()), int(z.mean(1).argmax())


def runtime(weights, folder):
    model = verify(weights)
    if sha(folder / "q60.npz") != load(folder / "model.json")["model"]:
        raise ValueError("changed head")
    cache = folder / "models"
    cache.mkdir(exist_ok=True)
    for file in (weights / "direction.npz", folder / "q60.npz"):
        shutil.copyfile(file, cache / file.name)
    return Generator(weights), model, ssm._selector("joint60", cache)


def choose(weights, refs, folder):
    gen, base, model = runtime(weights, folder)
    src, groups, bank, meta = read(folder)
    control = shuffled(refs, base, load(folder / "model.json")["shuffle_seed"])
    selected = {}
    anchored = events = 0
    for text, raw in src.items():
        k = digest(text)
        restored, x = ssm_codec.unpack(ssm_codec.pack(text, raw))
        if text != restored or x.tobytes() != raw.tobytes():
            raise ValueError("source drift")
        g = groups[k]
        extended = expand(g)
        opts = extended["options"]
        v = np.stack([bank[o["text"]] for o in opts])
        # Exact same nine entries for both readers, no access to the larger cache.
        same = Offline({o["text"]: bank[o["text"]] for o in g["options"]})
        picks = {}
        for tag, reader in (("q56", base), ("joint60", model)):
            answer = ssm.decode(x, gen, same, selector=reader)
            if (
                answer["verified"]
                or answer["options"] != g["options"]
                or answer["route"] != g["route"]
            ):
                raise ValueError("SSM candidate drift")
            picks[tag] = answer["selected"]["index"]
        cos = unit(v[:9]) @ unit(x)[0]
        picks["cosine"] = int(cos.argmax())
        if g["route"] == "event":
            events += 1
            _, _, _, rank = margins(model.state, x, g, v[:9])
            if cos.max() < ANCHOR and rank.argmax() != picks["q56"]:
                raise ValueError("different comparator")
            picks["q56x"] = base.select(x, extended, v)["index"]
            picks["joint60x"] = predict(model.state, x, extended, v, expanded=True)
            for mode in ("role", "fields"):
                picks[mode] = predict(model.state, x, g, v[:9], mode=mode)
            picks["shuffled"] = predict(control, x, g, v[:9])
            actor = opts[picks["joint60"]]["frame"]["actor"]
            choices = [
                i for i, o in enumerate(opts[:9]) if o["frame"]["actor"] != actor
            ]
            picks["inverted"] = max(choices, key=lambda i: cos[i])
            picks["grid"], picks["gridx"], picks["meanx"] = grid(x, opts, bank)
            anchored += int(cos.max() >= ANCHOR)
        else:
            picks.update({arm: picks["cosine"] for arm in ARMS if arm not in picks})
        selected[k] = {arm: opts[picks[arm]]["text"] for arm in ARMS}
    # Re-embed delivered strings by looking up their exact held-fixed encoder keys.
    inputs = sorted({s for row in selected.values() for s in row.values()}, key=digest)
    extra = sorted(
        {o["text"] for s in inputs for o in gen.propose(bank[s])["options"]}
        - bank.keys(),
        key=digest,
    )
    batches(folder, "return", extra)
    save(folder / "selected.json", selected)
    lock = {
        tag: sha(folder / (tag + ".json"))
        for tag in ("selected", "menu", "model", "lists")
    }
    lock.update(
        batches=meta,
        inputs=len(inputs),
        missing=len(extra),
        events=events,
        anchors=anchored,
        keys=digest("\n".join(extra)),
    )
    save(folder / "return-lock.json", lock)
    return lock


def finish(weights, folder):
    lock = load(folder / "return-lock.json")
    for name in ("selected", "menu", "model", "lists"):
        if sha(folder / (name + ".json")) != lock[name]:
            raise ValueError("choice drift " + name)
    _, _, bank, meta = read(folder)
    extra, batches = stream(folder, "return") if lock["missing"] else ({}, {})
    if (
        lock["batches"] != meta
        or len(extra) != lock["missing"]
        or lock["keys"] != digest("\n".join(extra))
    ):
        raise ValueError("changed feedback")
    bank.update(extra)
    gen, base, _ = runtime(weights, folder)
    offline = Offline(bank)
    captions = sorted(
        {s for row in load(folder / "selected.json").values() for s in row.values()},
        key=digest,
    )
    if len(captions) != lock["inputs"]:
        raise ValueError("unsealed outputs")
    returned = {}
    for text in captions:
        out = ssm.decode(bank[text], gen, offline, selector=base)
        if out["verified"] or out["selected"]["verified"]:
            raise ValueError("unverified return required")
        returned[text] = {"text": out["selected"]["caption"], "route": out["route"]}
    save(folder / "received.json", returned)
    save(
        folder / "delivery-lock.json",
        {
            "return": sha(folder / "return-lock.json"),
            "received": sha(folder / "received.json"),
            "batches": batches,
        },
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    mode, wt, d, *refs = sys.argv[1:]
    if mode == "choose":
        out = choose(Path(wt), tuple(map(Path, refs)), Path(d))
        print({k: out[k] for k in ("events", "anchors", "inputs", "missing")})
    elif mode == "finish":
        finish(Path(wt), Path(d))
    else:
        raise ValueError(mode)
