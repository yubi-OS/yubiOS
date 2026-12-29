"""Q65 offline freeze. No target, partner, context key or label reaches a selector."""

from pathlib import Path

import numpy as np
import ssm
import ssm_codec
from q53_data import load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator, parse
from q57_cache import stream
from q61_sources import carrier
from q63_predicate import AllVerbs
from q63_run import lock
from q64_reader import HISTORY, Router
from q64_run import chart, menu, passive
from q64b_panel import accepted
from q64b_sign import SignRouter
from q65_panel import ROOT

ARMS = ("stock", "q56", "refit", "wide", "q64", "q64b", "nine", "q65")
NARROW = ("stock", "nine")
RETURN = ("stock", "q56", "q64b", "nine", "q65")


def archive(name, guarded=False):
    return ROOT / (("guarded-" if guarded else "") + name)


def frozen(folder, name, guarded=False):
    file = folder / (name + ".json")
    if sha(file) != sha(archive(file.name, guarded)):
        raise ValueError("changed Q65 " + name)
    return load(file)


def inputs(folder, weights, *, guarded=False):
    if lock(weights) != load(HISTORY / "fit.json"):
        raise ValueError("Q63 controls changed")
    data, src = stream(folder, "source")
    spans, sub = stream(folder, "span")
    audit = frozen(folder, "inventory", guarded)
    design = frozen(folder, "design", guarded)
    if (
        digest("\n".join(data)) != audit["inputs"]
        or digest("\n".join(spans)) != design["span_inputs"]
        or sha(folder / "cuts.json") != design["cuts"]
        or sha(folder / "panel.json") != audit["panel"]
        or set(data) & set(spans)
    ):
        raise ValueError("Q65 input drift")
    return data | spans, src | sub


def propose(folder, weights, *, guarded=False):
    data, receipts = inputs(folder, weights, guarded=guarded)
    g = Generator(weights)
    gen = AllVerbs(g)
    options = {}
    charts = set()
    for text, x in data.items():
        original, v = ssm_codec.unpack(ssm_codec.pack(text, x))
        if original != text or v.tobytes() != x.tobytes():
            raise ValueError("lossless codec failure")
        m = menu(gen, v)
        if m:
            if len(m) != 29 or m[:9] != menu(g, v):
                raise ValueError("Q56 generator drift")
            f = parse(m[0])
            charts.update(chart(sorted((f["actor"], f["recipient"]))))
        options[digest(text)] = m
    captions = {s for m in options.values() for s in m}
    keys = sorted(captions | charts, key=digest)
    ids = {s: j for j, s in enumerate(keys)}
    save(folder / "captions.json", keys)
    save(folder / "menu.json", {k: [ids[x] for x in m] for k, m in options.items()})
    batches(folder, "keys", keys)
    save(
        folder / "lists.json",
        {
            "source": receipts,
            "observations": len(options),
            "codec": len(data),
            "chart": len(charts),
            "options": len(captions),
            "empty": sum(not m for m in options.values()),
            "menu": sha(folder / "menu.json"),
            "captions": sha(folder / "captions.json"),
            "q64": sha(ROOT.parent / "q64/router.json"),
            "q64b": sha(weights / "q64b-sign.json"),
        },
    )


def readers(weights, file, *, guarded=False):
    if guarded:
        from q65_guarded import Guarded as Reader
    else:
        from q65_reader import Reader

    old = Router(weights)
    current = Reader(weights, file)
    return dict(
        zip(
            ARMS,
            (
                old.original,
                old.original,
                old.wide.matched(),
                old.wide,
                old,
                SignRouter(weights),
                current,
                current,
            ),
            strict=True,
        )
    )


def choose(folder, weights, *, guarded=False):
    source, receipts = inputs(folder, weights, guarded=guarded)
    meta = frozen(folder, "lists", guarded)
    keys, hashes = stream(folder, "keys")
    menus = frozen(folder, "menu", guarded)
    captions = frozen(folder, "captions", guarded)
    model = folder / "q65.npz"
    if (
        list(keys) != captions
        or receipts != meta["source"]
        or sha(model) != sha(ROOT / "q65.npz")
        or meta["q64b"] != sha(weights / "q64b-sign.json")
        or meta["q64"] != sha(ROOT.parent / "q64/router.json")
    ):
        raise ValueError("model, order or inputs drift")
    controls = readers(weights, model, guarded=guarded)
    picks = {}
    selected = set()
    extra = set()
    for text, x in source.items():
        k = digest(text)
        m = menus[k]
        picks[k] = []
        if not m:
            continue
        opts = [{"text": captions[j], "frame": parse(captions[j])} for j in m]
        v = np.stack([keys[o["text"]] for o in opts])
        for arm, reader in controls.items():
            n = 9 if arm in NARROW else 29
            proposal = {"route": "event", "options": opts[:n]}
            pick = ssm._pick(x, proposal, v[:n], reader)
            picks[k].append(pick["index"])
            if arm in RETURN:
                selected.add(pick["caption"])
                extra.update(passive(pick["frame"]))
    save(folder / "picks.json", picks)
    cuts = load(folder / "cuts.json")
    for text in source:
        k = digest(text)
        if k in cuts:
            for mention in accepted(cuts[k]["trace"]):
                sub = digest(carrier(text, *mention["span"]))
                f = mention["frame"]
                if any(parse(captions[j]) == f for j in menus[sub]):
                    extra.update(passive(f))
    gen = AllVerbs(Generator(weights))
    for t in sorted(selected):
        extra.update(menu(gen, keys[t]))
    need = sorted(extra - set(keys), key=digest)
    batches(folder, "extra", need)
    save(
        folder / "choices.json",
        {
            "arms": list(ARMS),
            **({"variant": "guarded"} if guarded else {}),
            "picks": sha(folder / "picks.json"),
            "model": sha(model),
            "keys": hashes,
            "extra": len(need),
            "extra_digest": digest("\n".join(need)),
            "selected": len(selected),
            "lists": sha(folder / "lists.json"),
        },
    )


if __name__ == "__main__":
    import sys

    import torch

    torch.set_num_threads(1)
    {"propose": propose, "choose": choose}[sys.argv[1]](*map(Path, sys.argv[2:]))
