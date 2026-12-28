"""The numerical path stops at sealed selections before reading target frames."""

from pathlib import Path

import numpy as np
import ssm
import ssm_codec
from q53_data import HERE, load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator, parse
from q56v_acquire import verify
from q57_cache import stream
from q61_run import Frozen
from q62_fusion import Fusion
from q62_reference import ROOT as PRIOR
from q63_panel import ROOT
from q63_predicate import AllVerbs, Predicate, fit

ARMS = (
    "q56_13",
    "matched_13",
    "q62b_13",
    "q63_13",
    "q56_29",
    "matched_29",
    "q62b_29",
    "q63_29",
    "plain_29",
    "reanchor_29",
)


def frozen(folder, name):
    path = folder / (name + ".json")
    if sha(path) != sha(ROOT / path.name):
        raise ValueError("changed artifact " + name)
    return load(path)


def lock(weights):
    verify(weights)
    weights = Path(weights)
    if (
        sha(weights / "q62.npz") != load(PRIOR / "fit.json")["model"]
        or sha(weights / "q62-presence.npy")
        != load(PRIOR / "placement/freeze.json")["gate"]
    ):
        raise ValueError("Q62 checkpoint drift")
    return {
        "weights": {
            f.name: sha(f)
            for f in sorted(weights.iterdir())
            if f.suffix in (".npy", ".npz")
        },
        "code": {
            p: sha(HERE / p)
            for p in (
                "q63_predicate.py",
                "q63_panel.py",
                "q62_fusion.py",
                "q62_selector.py",
                "q63_identity.py",
            )
        },
        "references": 5376,
        "proposals": 3584,
        "training": "q62/fit.json",
    }


def refit(source, weights):
    if not np.array_equal(
        fit(source), np.load(weights / "q63-background.npy", allow_pickle=False)
    ):
        raise ValueError("fit mismatch")
    if lock(weights) != load(ROOT / "fit.json"):
        raise ValueError("model drift")


def sources(folder, weights):
    if lock(weights) != load(ROOT / "fit.json"):
        raise ValueError("model receipt")
    x, meta = stream(folder, "source")
    audit = frozen(folder, "audit")
    if digest("\n".join(x)) != audit["keys"] or len(x) != audit["rows"]:
        raise ValueError("observation receipt")
    for t, v in x.items():
        t1, v1 = ssm_codec.unpack(ssm_codec.pack(t, v))
        if t1 != t or v1.tobytes() != v.tobytes():
            raise ValueError("packet drift")
    return x, meta


def propose(folder, weights):
    x, meta = sources(folder, weights)
    gen = AllVerbs(Generator(weights))
    menus = {}
    for t, v in x.items():
        g = gen.propose(v)
        menus[digest(t)] = (
            [o["text"] for o in g["options"]] if g["route"] == "event" else []
        )
    keys = sorted({k for m in menus.values() for k in m}, key=digest)
    if set(x).intersection(keys):
        raise ValueError("test in caption bank")
    nums = {k: i for i, k in enumerate(keys)}
    save(folder / "captions.json", keys)
    save(folder / "menu.json", {k: [nums[c] for c in m] for k, m in menus.items()})
    batches(folder, "keys", keys)
    receipt = {
        "source": meta,
        "inputs": len(x),
        "deferred": sum(not m for m in menus.values()),
        "feedback": len(keys),
        "narrow": len({c for m in menus.values() for c in m[:13]}),
        "menu": sha(folder / "menu.json"),
        "captions": sha(folder / "captions.json"),
    }
    save(folder / "lists.json", receipt)
    return receipt


def readers(weights):
    q = Fusion(weights)
    return {
        "q56": verify(weights),
        "matched": q.matched(),
        "q62b": q,
        "wide": Predicate(weights, "wide"),
        **{m: Predicate(weights, m) for m in ("q63", "plain", "reanchor")},
    }


def decide(x, menu, bank, models):
    if not menu:
        return dict.fromkeys(ARMS), None
    choices = {}
    for width in (13, 29):
        options = [{"text": t, "frame": parse(t)} for t in menu[:width]]
        g = {"route": "event", "options": options}
        keys = np.stack([bank[o["text"]] for o in options])
        for arm in ARMS:
            mode, n = arm.split("_")
            if int(n) != width:
                continue
            reader = models["wide" if arm == "q62b_29" else mode]
            out = reader.select(x, g, keys)
            if (
                width == 13
                and mode == "q62b"
                and out["index"] != models["wide"].select(x, g, keys)["index"]
            ):
                raise ValueError("Q62b extension drift")
            choices[arm] = out["index"]
            if arm == "q63_29":
                live = out
    return choices, live


def select(folder, weights):
    x, meta = sources(folder, weights)
    lock = frozen(folder, "lists")
    keys, received = stream(folder, "keys")
    menus = frozen(folder, "menu")
    if (
        list(keys) != frozen(folder, "captions")
        or lock["source"] != meta
        or {digest(t) for t in x} != menus.keys()
    ):
        raise ValueError("key data drift")
    models = readers(weights)
    gen = AllVerbs(Generator(weights))
    bank = Frozen(keys)
    captions = list(keys)
    picks = {}
    for text, v in x.items():
        k = digest(text)
        menu = [captions[i] for i in menus[k]]
        picks[k], live = decide(v, menu, keys, models)
        if menu:
            result = ssm.decode(v, gen, bank, selector=models["q63"])
            if (
                result["verified"]
                or live != result["selected"]
                or menu != [o["text"] for o in result["options"]]
            ):
                raise ValueError("workflow mismatch")
    save(folder / "picks.json", picks)
    selected = sorted(
        {captions[menus[k][r["q63_29"]]] for k, r in picks.items() if menus[k]},
        key=digest,
    )
    save(folder / "selected.json", selected)
    receipt = {
        "keys": received,
        "lists": sha(folder / "lists.json"),
        "picks": sha(folder / "picks.json"),
        "selected": sha(folder / "selected.json"),
        "runtime": len(picks) - lock["deferred"],
        "unique_selected": len(selected),
        "arms": list(ARMS),
    }
    save(folder / "choices.json", receipt)
    return receipt
