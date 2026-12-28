"""Locked numerical stages. No test annotations are used to generate or select."""

import numpy as np
import ssm_codec
from q53_data import load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator, parse
from q56v_acquire import verify
from q57_cache import stream
from q60_acquire import expand
from q61_run import choose, keys
from q62_events import Expanded
from q62_reference import ROOT
from q62_selector import MODES, Reader


def fixed(folder, name):
    file = folder / (name + ".json")
    if sha(file) != sha(ROOT / file.name):
        raise ValueError("changed file " + name)
    return load(file)


def vectors(folder):
    audit = fixed(folder, "audit")
    src, meta = stream(folder, "source")
    if len(src) != audit["inputs"] or digest("\n".join(src)) != audit["keys"]:
        raise ValueError("input drift")
    bank = {}
    for t, x in src.items():
        new, y = ssm_codec.unpack(ssm_codec.pack(t, x))
        if new != t or y.tobytes() != x.tobytes():
            raise ValueError("lossless drift")
        bank[digest(t)] = y
    return bank, meta


def propose(weights, folder):
    verify(weights)
    model = Generator(weights)
    x, meta = vectors(folder)
    menus = {}
    for k, row in x.items():
        g = expand(model.propose(row))
        menus[k] = [o["text"] for o in g["options"]] if g["route"] == "event" else []
    captions = keys(menus)
    if any(digest(t) in x for t in captions):
        raise ValueError("source equals feedback")
    index = {t: i for i, t in enumerate(captions)}
    save(folder / "captions.json", captions)
    save(
        folder / "menu.json",
        {k: [index[t] for t in texts] for k, texts in menus.items()},
    )
    batches(folder, "feedback", captions)
    receipt = {
        "inputs": meta,
        "files": {
            name: sha(folder / (name + ".json"))
            for name in ("audit", "fit", "captions", "menu")
        },
        "menus": len(x),
        "deferred": sum(not m for m in menus.values()),
        "feedback": len(captions),
    }
    save(folder / "lists.json", receipt)
    return receipt


def read_menus(folder):
    lock = fixed(folder, "lists")
    for name, h in lock["files"].items():
        if sha(folder / (name + ".json")) != h:
            raise ValueError("drift " + name)
    captions = fixed(folder, "captions")
    menu = fixed(folder, "menu")
    if (
        len(captions) != lock["feedback"]
        or len(menu) != lock["menus"]
        or sorted(set(captions), key=digest) != captions
        or any(
            len(v) not in (0, 13)
            or len(set(v)) != len(v)
            or any(type(i) is not int or not 0 <= i < len(captions) for i in v)
            for v in menu.values()
        )
    ):
        raise ValueError("invalid menu")
    return {k: [captions[i] for i in ids] for k, ids in menu.items()}


def readers(weights, folder):
    if sha(folder / "q62.npz") != fixed(folder, "fit")["model"]:
        raise ValueError("changed reader")
    methods = {mode: Reader(weights, mode, folder / "q62.npz") for mode in MODES}
    return {"q56": verify(weights), "matched": methods["q62"].matched(), **methods}


def select(weights, folder):
    x, meta = vectors(folder)
    menus = read_menus(folder)
    bank, feedback = stream(folder, "feedback")
    if (
        meta != fixed(folder, "lists")["inputs"]
        or list(bank) != keys(menus)
        or x.keys() != menus.keys()
    ):
        raise ValueError("changed inputs")
    models = readers(weights, folder)
    picks = {}
    for k, row in x.items():
        menu = menus[k]
        picks[k] = {}
        for width in (9, 13):
            options = [{"text": t, "frame": parse(t)} for t in menu[:width]]
            if menu:
                v = np.stack([bank[o["text"]] for o in options])
                g = {"route": "event", "options": options}
            for name, model in models.items():
                picks[k][name + "_" + str(width)] = (
                    int(model.select(row, g, v)["index"]) if menu else None
                )
    save(folder / "selected.json", picks)
    # Return every distinct primary-width selection, including controls.
    chosen = sorted(
        {
            menus[k][i]
            for k, arms in picks.items()
            for a, i in arms.items()
            if a.endswith("_13") and i is not None
        },
        key=digest,
    )
    generator = Expanded(Generator(weights))
    returned = {}
    for t in chosen:
        g = generator.propose(bank[t])
        returned[digest(t)] = (
            [o["text"] for o in g["options"]] if g["route"] == "event" else []
        )
    save(folder / "return.json", returned)
    extra = sorted(set(keys(returned)) - set(bank), key=digest)
    if extra:
        batches(folder, "extra", extra)
    receipt = {
        "feedback": feedback,
        "lists": sha(folder / "lists.json"),
        "selected": sha(folder / "selected.json"),
        "return": sha(folder / "return.json"),
        "distinct": len(chosen),
        "additional": len(extra),
    }
    save(folder / "choices.json", receipt)
    return receipt


def receive(weights, folder):
    lock = fixed(folder, "choices")
    menus = fixed(folder, "return")
    bank, meta = stream(folder, "feedback")
    extra, more = stream(folder, "extra") if lock["additional"] else ({}, {})
    if meta != lock["feedback"] or list(extra) != sorted(
        set(keys(menus)) - set(bank), key=digest
    ):
        raise ValueError("changed return keys")
    inputs = {digest(t): x for t, x in bank.items() if digest(t) in menus}
    generator = Expanded(Generator(weights))
    methods = readers(weights, folder)
    picks = {
        k: choose(generator, methods[k], bank | extra, inputs, menus)
        for k in ("q56", "q62")
    }
    result = {"extra": more, "choices": sha(folder / "choices.json"), "indices": picks}
    save(folder / "received.json", result)
    return len(inputs)
