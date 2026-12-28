"""Offline Q64 stages. Fit, generate, choose and seal before evaluating answers."""

from itertools import product

import numpy as np
import ssm
import ssm_codec
from q53_data import load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator, parse, phrase
from q57_cache import stream
from q61_run import Frozen
from q63_predicate import AllVerbs
from q63_run import lock
from q64_panel import ROOT
from q64_reader import HISTORY, Router

ARMS = ("stock", "q56", "refit", "wide", "q64")


def frozen(root, name):
    file = root / (name + ".json")
    if sha(file) != sha(ROOT / file.name):
        raise ValueError("changed " + name)
    return load(file)


def inputs(root, weights):
    if lock(weights) != load(HISTORY / "fit.json"):
        raise ValueError("model mismatch")
    data, meta = stream(root, "source")
    if digest("\n".join(data)) != frozen(root, "design")["inputs"]:
        raise ValueError("wrong observations")
    return data, meta


def chart(names):
    # Independent diagnostic. Use only the two proposed names, never target fields.
    for intro, i, passive, j in product(range(2), repeat=4):
        roster = names[j] + " and " + names[1 - j]
        a, b = names[i], names[1 - i]
        sentence = (
            f"{a} sent one parcel to {b}."
            if not passive
            else f"One parcel was sent to {b} by {a}."
        )
        yield (
            ("The parties are " if not intro else "List of participants includes ")
            + roster
            + ". "
            + sentence
        )


def menu(gen, x):
    proposal = gen.propose(x)
    return (
        [o["text"] for o in proposal["options"]] if proposal["route"] == "event" else []
    )


def propose(root, weights):
    data, meta = inputs(root, weights)
    gen = AllVerbs(Generator(weights))
    menus = {}
    names = set()
    for t, x in data.items():
        txt, v = ssm_codec.unpack(ssm_codec.pack(t, x))
        if t != txt or x.tobytes() != v.tobytes():
            raise ValueError("lossless codec drift")
        m = menu(gen, v)
        menus[digest(t)] = m
        if m:
            f = parse(m[0])
            names.add(tuple(sorted([f["actor"], f["recipient"]])))
    captions = {s for m in menus.values() for s in m}
    stage = {s for n in names for s in chart(n)}
    if set(data) & (captions | stage):
        raise ValueError("source also in feedback")
    keys = sorted(captions | stage, key=digest)
    index = {s: i for i, s in enumerate(keys)}
    save(root / "captions.json", keys)
    save(root / "menu.json", {k: [index[c] for c in m] for k, m in menus.items()})
    batches(root, "keys", keys)
    info = {
        "source": meta,
        "query_count": len(data),
        "narrow": len({s for m in menus.values() for s in m[:9]}),
        "captions": len(captions),
        "diagnostic": len(stage),
        "non_event": sum(not m for m in menus.values()),
        "menu": sha(root / "menu.json"),
        "keys": sha(root / "captions.json"),
        "gate": sha(ROOT / "router.json"),
    }
    save(root / "lists.json", info)
    return info


def passive(f):
    names = sorted([f["actor"], f["recipient"]])
    other = 2 if f["count"] != 2 else 3
    refs = [
        phrase(dict(f, actor=n, recipient=names[1 - i], count=other), "passive")
        for i, n in enumerate(names)
    ]
    return [phrase(f, "passive"), *refs]


def choose(root, weights):
    data, meta = inputs(root, weights)
    info = frozen(root, "lists")
    bank, log = stream(root, "keys")
    captions = load(root / "captions.json")
    if (
        meta != info["source"]
        or list(bank) != captions
        or sha(root / "captions.json") != info["keys"]
        or sha(root / "menu.json") != info["menu"]
        or info["gate"] != sha(ROOT / "router.json")
    ):
        raise ValueError("candidate lock")
    menus = load(root / "menu.json")
    router = Router(weights)
    base = router.original
    models = [base, base, router.wide.matched(), router.wide]
    gen = AllVerbs(Generator(weights))
    feedback = Frozen(bank)
    selected = set()
    extra = set()
    picks = {}
    for t, x in data.items():
        k = digest(t)
        m = [captions[j] for j in menus[k]]
        if not m:
            picks[k] = []
            continue
        opts = [{"text": s, "frame": parse(s)} for s in m]
        keys = np.stack([bank[s] for s in m])
        ids = []
        for model, w in zip(models, (9, 29, 29, 29), strict=True):
            g = {"route": "event", "options": opts[:w]}
            ids.append(model.select(x, g, keys[:w])["index"])
        live = ssm.decode(x, gen, feedback, selector=router)
        if live["verified"] or live["options"] != opts:
            raise ValueError("live SSM drift")
        ids.append(live["selected"]["index"])
        picks[k] = ids
        for i in (ids[1], ids[-1]):
            selected.add(m[i])
            extra.update(passive(opts[i]["frame"]))
    # Lock choices before asking for any additional return-path keys.
    save(root / "picks.json", picks)
    for s in sorted(selected):
        extra.update(menu(gen, bank[s]))
    need = sorted(extra - set(bank), key=digest)
    batches(root, "extra", need)
    receipt = {
        "selected": len(selected),
        "extra": len(need),
        "keys": log,
        "picks": sha(root / "picks.json"),
        "arms": list(ARMS),
        "live": sum(bool(p) for p in picks.values()),
    }
    save(root / "choices.json", receipt)
    return receipt
