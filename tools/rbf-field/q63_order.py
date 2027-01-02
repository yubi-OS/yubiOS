"""Post-primary grammatical intervention with identical caption evidence."""

import re
from collections import Counter

import ssm_codec
from q53_data import save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import parse
from q57_cache import stream
from q62_score import roles
from q63_panel import ROOT
from q63_run import ARMS, decide, frozen, readers


def prepare(folder):
    rows = frozen(folder, "panel")
    pairs = {}
    for row in rows:
        if row["panel"] == "focus" and row["form"] == 2:
            old = row["text"]
            new, n = re.subn(
                r"\bby ([A-Z][a-z]+) to ([A-Z][a-z]+)\b", r"to \2 by \1", old
            )
            if n != 1:
                raise ValueError("invalid passive edit")
            pairs[digest(old)] = new
    texts = sorted(set(pairs.values()), key=digest)
    if len(texts) != 320 or set(texts).intersection(r["text"] for r in rows):
        raise ValueError("duplicate edit")
    batches(folder, "order", texts)
    save(folder / "order.json", pairs)


def select(folder, weights):
    bank, meta = stream(folder, "keys")
    x, receipt = stream(folder, "order")
    if meta != frozen(folder, "choices")["keys"]:
        raise ValueError("changed captions")
    captions = frozen(folder, "captions")
    menus = frozen(folder, "menu")
    models = readers(weights)
    selected = {}
    for k, text in frozen(folder, "order").items():
        v = x[text]
        u, y = ssm_codec.unpack(ssm_codec.pack(text, v))
        if u != text or y.tobytes() != v.tobytes():
            raise ValueError("packet")
        selected[k], _ = decide(y, [captions[i] for i in menus[k]], bank, models)
    save(
        folder / "order-picks.json",
        {"receipt": receipt, "choices": selected, "menu": sha(folder / "menu.json")},
    )


def evaluate(folder=ROOT):
    captions = [parse(t) for t in frozen(folder, "captions")]
    menus = frozen(folder, "menu")
    previous = frozen(folder, "picks")
    current = frozen(folder, "order-picks")["choices"]
    out = {k: {a: Counter() for a in ARMS} for k in ("alone", "competing")}
    for r in frozen(folder, "panel"):
        k = digest(r["text"])
        if k not in current:
            continue
        g = r["gold"]
        m = menus[k]
        for a in ARMS:
            c = out["alone" if r["noise"] == "clean" else "competing"][a]
            before, after = [captions[m[p[k][a]]] for p in (previous, current)]
            c["n"] += 1
            c["offered"] += g in [captions[i] for i in m[: int(a[-2:])]]
            for name, key in [
                ("direction", roles),
                ("fact", lambda f: f),
                ("verb", lambda f: f["verb"]),
                ("polarity", lambda f: f["negative"]),
            ]:
                left = key(before) == key(g)
                right = key(after) == key(g)
                c[name + "_before"] += left
                c[name + "_after"] += right
                c[name + "_gain"] += right and not left
                c[name + "_loss"] += left and not right
    return out
