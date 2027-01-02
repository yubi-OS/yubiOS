"""Rebuild unverified Q64b outputs from sealed observations. No scoring here."""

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
from q64b_panel import ROOT, accepted, rows
from q64b_sign import SignRouter

ARMS = ("stock", "q56", "refit", "wide", "q64", "q64b")


def frozen(folder, name):
    p = folder / (name + ".json")
    if sha(p) != sha(ROOT / p.name):
        raise ValueError("changed " + name)
    return load(p)


def inputs(folder, weights):
    if lock(weights) != load(HISTORY / "fit.json"):
        raise ValueError("wrong Q63 controls")
    data, meta = stream(folder, "source")
    spans, raw = stream(folder, "span")
    if (
        digest("\n".join(data)) != frozen(folder, "inventory")["inputs"]
        or digest("\n".join(spans)) != frozen(folder, "design")["span_inputs"]
        or set(data) & set(spans)
    ):
        raise ValueError("source drift")
    return data | spans, meta | raw


def propose(folder, weights):
    data, meta = inputs(folder, weights)
    gen = AllVerbs(Generator(weights))
    selections = {}
    chart_keys = set()
    for t, x in data.items():
        original, v = ssm_codec.unpack(ssm_codec.pack(t, x))
        if original != t or v.tobytes() != x.tobytes():
            raise ValueError("codec mismatch")
        m = menu(gen, v)
        selections[digest(t)] = m
        if m:
            f = parse(m[0])
            chart_keys.update(chart(sorted([f["actor"], f["recipient"]])))
    captions = {s for m in selections.values() for s in m}
    keys = sorted(captions | chart_keys, key=digest)
    index = {k: i for i, k in enumerate(keys)}
    save(folder / "captions.json", keys)
    save(
        folder / "menu.json", {k: [index[s] for s in m] for k, m in selections.items()}
    )
    batches(folder, "keys", keys)
    info = {
        "observations": len(data),
        "source": meta,
        "captions": len(captions),
        "chart": len(chart_keys),
        "also_source": len(set(keys) & set(data)),
        "keys": sha(folder / "captions.json"),
        "menu": sha(folder / "menu.json"),
        "polarity": sha(ROOT / "polarity.json"),
        "router": sha(ROOT.parent / "q64/router.json"),
    }
    save(folder / "lists.json", info)
    return info


def contrasts():
    """Use only text pairs, after single-view inference has been sealed."""
    lines = {r["id"]: r["text"] for r in rows() if r.get("view") in ("cue", "neutral")}
    for tag, t in lines.items():
        if tag.endswith("-cue"):
            alt = lines[tag.removesuffix("cue") + "neutral"]
            diff = [
                (u, v) for u, v in zip(t.split(), alt.split(), strict=True) if u != v
            ]
            if diff not in ([("never", "almost")], [("not", "widely")]):
                raise ValueError("not a matched contrast")
            yield t, alt


def choose(folder, weights):
    data, meta = inputs(folder, weights)
    info = frozen(folder, "lists")
    bank, hashes = stream(folder, "keys")
    captions = frozen(folder, "captions")
    menus = frozen(folder, "menu")
    if (
        info["source"] != meta
        or list(bank) != captions
        or sha(folder / "captions.json") != info["keys"]
        or sha(folder / "menu.json") != info["menu"]
        or info["polarity"] != sha(ROOT / "polarity.json")
        or info["router"] != sha(ROOT.parent / "q64/router.json")
    ):
        raise ValueError("changed feedback or readers")
    reader = SignRouter(weights)
    prior = Router(weights)
    original = reader.original
    controls = [original, original, reader.wide.matched(), reader.wide, prior]
    gen = AllVerbs(Generator(weights))
    picks = {}
    selected = set()
    extra = set()

    def options(k):
        m = [captions[j] for j in menus[k]]
        return [{"text": t, "frame": parse(t)} for t in m], np.stack(
            [bank[t] for t in m]
        )

    for t, x in data.items():
        k = digest(t)
        if not menus[k]:
            picks[k] = []
            continue
        opts, keys = options(k)
        ids = []
        for control, width in zip(controls, (9, 29, 29, 29, 29), strict=True):
            p = {"route": "event", "options": opts[:width]}
            ids.append(ssm._pick(x, p, keys[:width], control)["index"])
        full = {"route": "event", "options": opts}
        ids.append(ssm._pick(x, full, keys, reader)["index"])
        picks[k] = ids
        for j in ids[-2:]:
            selected.add(opts[j]["text"])
            extra.update(passive(opts[j]["frame"]))
    save(folder / "picks.json", picks)
    # Retain the Q64 menu from the cue report only for this diagnostic.
    matched = {}
    for t, alt in contrasts():
        k = digest(t)
        if not menus[k]:
            matched[k] = None
        else:
            opts, keys = options(k)
            matched[k] = ssm._pick(
                data[alt], {"route": "event", "options": opts}, keys, prior
            )["index"]
    save(folder / "matched.json", matched)
    cuts = load(folder / "cuts.json")
    if sha(folder / "cuts.json") != frozen(folder, "design")["cuts"]:
        raise ValueError("changed source proposals")
    for t in data:
        if digest(t) in cuts:
            for mention in accepted(cuts[digest(t)]["trace"]):
                k = digest(carrier(t, *mention["span"]))
                f = mention["frame"]
                if any(parse(captions[j]) == f for j in menus[k]):
                    extra.update(passive(f))
    for t in sorted(selected):
        extra.update(menu(gen, bank[t]))
    need = sorted(extra - set(bank), key=digest)
    batches(folder, "extra", need)
    receipt = {
        "arms": list(ARMS),
        "picks": sha(folder / "picks.json"),
        "matched": sha(folder / "matched.json"),
        "keys": hashes,
        "extra": len(need),
        "extra_digest": digest("\n".join(need)),
        "selected": len(selected),
    }
    save(folder / "choices.json", receipt)
    return receipt
