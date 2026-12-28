"""Generate menus from one vector at a time. No evaluation labels in this module."""

import itertools
import sys
from pathlib import Path

import torch
from q53_data import load, save, sha
from q55_data import batches
from q55_frames import PAST
from q55_freeze import digest
from q55b_generate import PART, Generator, parse, phrase
from q56v_acquire import verify
from q57_cache import stream


def swap(f):
    return dict(f, actor=f["recipient"], recipient=f["actor"])


def expand(proposal):
    if proposal["route"] != "event":
        return proposal
    options = proposal["options"]
    first = options[0]
    f = first["frame"]
    other = options[6]["frame"]
    if (
        len(options) != 9
        or any(parse(o["text"]) != o["frame"] for o in options)
        or options[5]["frame"] != swap(f)
        or options[7]["frame"] != dict(f, negative=not f["negative"])
        or other != dict(f, verb=other["verb"])
        or f["verb"] == other["verb"]
    ):
        raise ValueError("unexpected Q55b event")
    style = "active" if first["text"] == phrase(f) else "passive"
    if phrase(f, style) != first["text"]:
        raise ValueError("unknown primary rendering")
    out = list(options)
    for frame in (
        swap(other),
        swap(options[7]["frame"]),
        dict(other, negative=not f["negative"]),
        dict(swap(other), negative=not f["negative"]),
    ):
        out.append({"frame": frame, "text": phrase(frame, style)})
    if len({o["text"] for o in out}) != 13:
        raise ValueError("duplicate")
    return dict(proposal, options=out)


def styles(f):
    a, b, v, n, t, neg = (
        f[k] for k in ("actor", "recipient", "verb", "count", "item", "negative")
    )
    active = f"did not {v}" if neg else PAST[v]
    passive = ("not " if neg else "") + PART[v]
    return (
        phrase(f),
        f"To {b}, {a} {active} {n} {t}.",
        f"{n} {t} were {passive} by {a} to {b}.",
        phrase(f, "passive"),
    )


def inventory(groups):
    menu = {}
    primary, extra, probes = set(), set(), set()
    for k, g in groups.items():
        opts = expand(g)["options"]
        menu[k] = [o["text"] for o in opts]
        primary.update(menu[k][:9])
        extra.update(menu[k][9:])
        if g["route"] == "event":
            probes.update(
                itertools.chain.from_iterable(styles(o["frame"]) for o in opts)
            )
    return menu, {
        k: sorted(s, key=digest)
        for k, s in (
            ("feedback", primary),
            ("expand", extra - primary),
            ("grid", probes - primary - extra),
        )
    }


def freeze(weights, folder):
    verify(weights)
    x, meta = stream(folder, "source")
    gen = Generator(weights)
    groups = {digest(t): gen.propose(v) for t, v in x.items()}
    menu, sets = inventory(groups)
    save(folder / "proposals.json", groups)
    save(folder / "menu.json", menu)
    info = {
        "source": meta,
        "direction": sha(weights / "direction.npz"),
        "rows": len(groups),
        "events": sum(g["route"] == "event" for g in groups.values()),
        "proposals": sha(folder / "proposals.json"),
        "menu": sha(folder / "menu.json"),
        "keys": {},
    }
    for tag, texts in sets.items():
        if set(texts) & x.keys():
            raise ValueError("probe matches evaluation source")
        batches(folder, tag, texts)
        info["keys"][tag] = {"count": len(texts), "digest": digest("\n".join(texts))}
    save(folder / "lists.json", info)
    return info


def read(folder):
    lock = load(folder / "lists.json")
    src, meta = stream(folder, "source")
    groups = load(folder / "proposals.json")
    menu, sets = inventory(groups)
    if (
        meta != lock["source"]
        or set(groups) != {digest(t) for t in src}
        or sha(folder / "proposals.json") != lock["proposals"]
        or sha(folder / "menu.json") != lock["menu"]
        or load(folder / "menu.json") != menu
    ):
        raise ValueError("list drift")
    bank, receipts = {}, {}
    for tag, texts in sets.items():
        data, rec = stream(folder, tag) if texts else ({}, {})
        if list(data) != texts or lock["keys"][tag] != {
            "count": len(texts),
            "digest": digest("\n".join(texts)),
        }:
            raise ValueError("feedback drift")
        bank.update(data)
        receipts.update(rec)
    return src, groups, bank, receipts


if __name__ == "__main__":
    torch.set_num_threads(1)
    print(freeze(*map(Path, sys.argv[1:])))
