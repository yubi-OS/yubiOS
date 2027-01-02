"""Q64b sign controls. Remove the pair penalty, then remove the edited rows."""

import json
from copy import copy

import numpy as np
from q53_data import load, sha
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q57_cache import stream
from q64_edit import edit
from q64_panel import PANELS, generate
from q64_panel import ROOT as PRIOR
from q64b_run import ARMS, ROOT, frozen
from q64b_sign import SignRouter, solve


def controls(training, weights):
    """Use the same centered ridge objective with an empty contrast matrix."""
    base = SignRouter(weights)
    reports = list(generate())
    source, meta = stream(training, "source")
    edits, other = stream(training, "edit")
    if (
        digest(json.dumps(reports, sort_keys=True))
        != load(PRIOR / "labels.json")["rows"]
        or meta != load(PRIOR / "lists.json")["source"]
        or other != load(PRIOR / "edit.json")["data"]
    ):
        raise ValueError("changed historical Q64 inputs")
    rows = [r for r in reports if r["type"] in PANELS]
    augmented = [
        (edit(r["text"])[0], r["facts"][0]["negative"])
        for r in rows
        if r["type"] == "minutes" and r["noise"] != "clean"
    ]
    if (len(rows), len(augmented)) != (1536, 512) or set(edits) != {
        k for k, _ in augmented
    }:
        raise ValueError("wrong Q64 training split")
    data = [source[r["text"]] for r in rows] + [edits[k] for k, _ in augmented]
    labels = [r["facts"][0]["negative"] for r in rows] + [v for _, v in augmented]
    x = unit(np.stack(data))
    y = np.where(labels, 1.0, -1.0)
    return _unpaired(base, x, y, len(rows))


def _unpaired(base, x, y, n):
    out = []
    for size in (n, len(y)):
        model = copy(base)
        model.axis, model.bias = solve(x[:size], y[:size], x[:0])
        out.append(model)
    return out


def _pick(models, x, ids, m, captions, bank):
    if not m and not ids:
        return []
    if (
        len(m) != 29
        or len(ids) != len(ARMS)
        or any(type(i) is not int or not 0 <= i < 29 for i in ids)
    ):
        raise ValueError("invalid frozen Q64 choices")
    texts = [captions[j] for j in m]
    keys = np.stack([bank[t] for t in texts])
    opts = [{"text": t, "frame": parse(t)} for t in texts]
    p = {"route": "event", "options": opts}
    i = ids[ARMS.index("q64")]
    original = {"route": "event", "index": i, "frame": opts[i]["frame"]}
    return [model.change(x, p, keys, original)["index"] for model in models]


def choose(folder, training, weights):
    """Return [original training only, augmented unpaired] menu indices per report."""
    models = controls(training, weights)
    src, meta = stream(folder, "source")
    bank, hashes = stream(folder, "keys")
    lists = load(ROOT / "lists.json")
    choices = load(ROOT / "choices.json")
    menus = frozen(folder, "menu")
    captions = frozen(folder, "captions")
    picks = load(folder / "picks.json")
    if (
        list(bank) != captions
        or choices["keys"] != hashes
        or choices["arms"] != list(ARMS)
        or choices["picks"] != sha(folder / "picks.json")
        or {k: v for k, v in lists["source"].items() if k.startswith("source")} != meta
        or digest("\n".join(src)) != load(ROOT / "inventory.json")["inputs"]
        or lists["keys"] != sha(folder / "captions.json")
        or lists["menu"] != sha(folder / "menu.json")
    ):
        raise ValueError("changed whole-report comparison")
    out = {}
    for text, x in src.items():
        k = digest(text)
        out[k] = _pick(models, x, picks[k], menus[k], captions, bank)
    return out
