"""Numerical stages for Q61. Keep target fields out of every choice."""

from collections import Counter

import q61_slots
import ssm
import ssm_codec
from q53_data import load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator, parse
from q56v_acquire import verify
from q57_cache import stream
from q61_panel import ROOT


def check(folder, name):
    file = folder / (name + ".json")
    if sha(file) != sha(ROOT / file.name):
        raise ValueError("changed " + name)
    return load(file)


def inputs(raw, folder):
    verify(raw / "weights")
    audit = check(folder, "audit")
    bank, meta = stream(folder, "source")
    if len(bank) != audit["inputs"] or digest("\n".join(bank)) != audit["source_keys"]:
        raise ValueError("source order")
    vectors = {}
    for text, x in bank.items():
        t, y = ssm_codec.unpack(ssm_codec.pack(text, x))
        if text != t or y.tobytes() != x.tobytes():
            raise ValueError("source packet drift")
        vectors[digest(t)] = y
    model = q61_slots.fit(raw)
    if q61_slots.receipt(model) != audit["slots"]:
        raise ValueError("changed slots")
    for row in check(folder, "panel"):
        key = digest(row["text"])
        for i, v in enumerate(q61_slots.predict(model, vectors[key])):
            vectors[f"{key}/{i}"] = v
    return vectors, meta


def menus_for(gen, vectors):
    menus = {}
    for key, x in vectors.items():
        p = gen.propose(x)
        menu = []
        if p["route"] == "event":
            menu = [o["text"] for o in p["options"]]
            if (
                len(menu) != 9
                or len(set(menu)) != 9
                or any(
                    parse(s) != o["frame"]
                    for s, o in zip(menu, p["options"], strict=True)
                )
            ):
                raise ValueError("event menu")
        menus[key] = menu
    return menus


def keys(menus):
    return sorted({s for menu in menus.values() for s in menu}, key=digest)


def propose(raw, folder):
    vectors, meta = inputs(raw, folder)
    menus = menus_for(Generator(raw / "weights"), vectors)
    captions = keys(menus)
    if any(digest(t) in vectors for t in captions):
        raise ValueError("exact source and candidate overlap")
    save(folder / "menu.json", menus)
    batches(folder, "feedback", captions)
    receipt = {
        "audit": sha(folder / "audit.json"),
        "source": meta,
        "lossless": load(folder / "audit.json")["inputs"],
        "routes": dict(Counter("event" if v else "defer" for v in menus.values())),
        "menu": sha(folder / "menu.json"),
        "feedback": len(captions),
        "keys": digest("\n".join(captions)),
    }
    save(folder / "lists.json", receipt)
    return receipt


class Frozen:
    def __init__(self, bank):
        self.bank = bank

    def get(self, texts):
        return {s: self.bank[s] for s in texts}


def choose(gen, selector, bank, vectors, menus):
    if menus.keys() != vectors.keys():
        raise ValueError("missing menu")
    indices = {}
    cache = Frozen(bank)
    for key, x in vectors.items():
        if not menus[key]:
            if gen.propose(x)["route"] == "event":
                raise ValueError("missed event route")
            indices[key] = None
            continue
        answer = ssm.decode(x, gen, cache, selector=selector)
        options = [o["text"] for o in answer["options"]]
        selection = answer["selected"]
        if options != menus[key] or answer["verified"] or selection["verified"]:
            raise ValueError("menu or verification drift")
        indices[key] = int(selection["index"])
    return indices


def select(raw, folder):
    lock = check(folder, "lists")
    menus = check(folder, "menu")
    vectors, meta = inputs(raw, folder)
    bank, feedback = stream(folder, "feedback")
    if meta != lock["source"] or list(bank) != keys(menus):
        raise ValueError("feedback or input drift")
    gen = Generator(raw / "weights")
    picks = choose(gen, verify(raw / "weights"), bank, vectors, menus)
    save(folder / "selected.json", picks)
    chosen = sorted(
        {menus[k][i] for k, i in picks.items() if i is not None}, key=digest
    )
    returned = menus_for(gen, {digest(s): bank[s] for s in chosen})
    save(folder / "return.json", returned)
    extra = sorted(set(keys(returned)) - set(bank), key=digest)
    batches(folder, "extra", extra)
    lock = {
        "lists": sha(folder / "lists.json"),
        "feedback": feedback,
        "selected": sha(folder / "selected.json"),
        "choices": len(picks),
        "distinct": len(chosen),
        "return": sha(folder / "return.json"),
        "extra": len(extra),
        "keys": digest("\n".join(extra)),
    }
    save(folder / "choices.json", lock)
    return lock


def receive(raw, folder):
    lock = check(folder, "choices")
    menus = check(folder, "return")
    bank, feedback = stream(folder, "feedback")
    extra, meta = stream(folder, "extra") if lock["extra"] else ({}, {})
    if feedback != lock["feedback"] or list(extra) != sorted(
        set(keys(menus)) - set(bank), key=digest
    ):
        raise ValueError("return inputs changed")
    vectors = {digest(k): v for k, v in bank.items() if digest(k) in menus}
    indices = choose(
        Generator(raw / "weights"),
        verify(raw / "weights"),
        bank | extra,
        vectors,
        menus,
    )
    result = {
        "extra": meta,
        "indices": indices,
        "choices": sha(folder / "choices.json"),
    }
    save(folder / "received.json", result)
    return result
