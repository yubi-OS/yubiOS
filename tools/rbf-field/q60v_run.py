"""Independent validation with frozen Q55b menus. No targets enter selection."""

from pathlib import Path

import numpy as np
import ssm_codec
from q53_data import load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator, parse
from q57_cache import stream
from q60_acquire import expand
from q60_mix import select
from q60v_fit import readers
from q60v_panel import ROOT

WIDTHS = (9, 13)
ARMS = tuple(f"{a}_{n}" for n in WIDTHS for a in ("base", "q56", "q60", "mix"))


def inputs(raw, folder):
    if sha(folder / "fit.json") != sha(ROOT / "fit.json"):
        raise ValueError("changed fit")
    models = readers(raw, folder)
    data, meta = stream(folder, "source")
    locked = load(ROOT / "audit.json")
    if len(data) != locked["rows"] or digest("\n".join(data)) != locked["texts"]:
        raise ValueError("source inventory drift")
    return data, meta, models


def keys(menus):
    return sorted({s for menu in menus.values() for s in menu}, key=digest)


def propose(raw, folder):
    """Read one source vector at a time. A rejected route cannot earn a hit."""
    data, meta, _ = inputs(raw, folder)
    gen = Generator(Path(raw) / "weights")
    menus, routes = {}, {}
    for text, row in data.items():
        t, x = ssm_codec.unpack(ssm_codec.pack(text, row))
        if t != text or row.tobytes() != x.tobytes():
            raise ValueError("lossless packet drift")
        proposal = gen.propose(x)
        key = digest(text)
        routes[key] = proposal["route"]
        menus[key] = (
            [o["text"] for o in expand(proposal)["options"]]
            if routes[key] == "event"
            else []
        )
    bank = keys(menus)
    if set(bank) & data.keys():
        raise ValueError("source feedback overlap")
    save(folder / "menu.json", menus)
    batches(folder, "feedback", bank)
    lock = {
        "fit": sha(folder / "fit.json"),
        "menu": sha(folder / "menu.json"),
        "audit": sha(ROOT / "audit.json"),
        "source": meta,
        "lossless": len(data),
        "routes": {
            r: list(routes.values()).count(r) for r in sorted(set(routes.values()))
        },
        "feedback": len(bank),
        "keys": digest("\n".join(bank)),
    }
    save(folder / "lists.json", lock)
    return lock


def rank(x, menu, bank, models):
    """The same adapted direction and field rule as the Q60 mixed analysis."""
    if not menu:
        return dict.fromkeys(ARMS)
    if len(menu) != 13 or len(set(menu)) != 13:
        raise ValueError("candidate count")
    base, role, joint = models
    indices = {}
    for n in WIDTHS:
        opts = [{"text": s, "frame": parse(s)} for s in menu[:n]]
        proposal = {"route": "event", "options": opts}
        vectors = np.stack([bank[s] for s in menu[:n]])
        indices[f"base_{n}"] = int(base.select(x, proposal, vectors)["index"])
        indices.update(select(x, proposal, vectors, role, joint))
        q, m = (opts[indices[f"{name}_{n}"]]["frame"] for name in ("q56", "mix"))
        if any(q[k] != m[k] for k in ("actor", "recipient")):
            raise ValueError("mixed direction drift")
    return indices


def choose(raw, folder):
    src, meta, models = inputs(raw, folder)
    lock = load(ROOT / "lists.json")
    if (
        sha(folder / "lists.json") != sha(ROOT / "lists.json")
        or meta != lock["source"]
        or sha(folder / "menu.json") != lock["menu"]
        or sha(folder / "fit.json") != lock["fit"]
        or sha(ROOT / "audit.json") != lock["audit"]
    ):
        raise ValueError("changed menu or inputs")
    menus = load(folder / "menu.json")
    bank, batches_used = stream(folder, "feedback")
    if keys(menus) != list(bank) or digest("\n".join(bank)) != lock["keys"]:
        raise ValueError("feedback drift")
    result = {
        digest(t): rank(x, menus[digest(t)], bank, models) for t, x in src.items()
    }
    save(folder / "selected.json", result)
    receipt = {
        "feedback": batches_used,
        "lists": sha(folder / "lists.json"),
        "selected": sha(folder / "selected.json"),
        "rows": len(result),
        "arms": list(ARMS),
    }
    save(folder / "choices.json", receipt)
    return receipt
