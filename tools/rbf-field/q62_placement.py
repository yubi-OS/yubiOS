"""Q62b locked menus and selections. Paired position comparison on fresh dyads."""

from collections import Counter

import numpy as np
import ssm
import ssm_codec
from q53_data import load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator
from q57_cache import stream
from q61_run import Frozen
from q62_events import Expanded
from q62_fusion import Fusion
from q62_matched import DEST
from q62_run import readers
from q62_score import contrast, frame, roles

ARMS = ("q56", "matched", "q62", "roles", "ungated", "fusion")


def fixed(folder, name):
    p = folder / (name + ".json")
    archive = DEST.parent / "modifier" if folder.name == "modifier" else DEST
    if sha(p) != sha(archive / p.name):
        raise ValueError("placement lock " + name)
    return load(p)


def sources(folder):
    lock = fixed(folder, "freeze")
    bank, meta = stream(folder, "placed")
    if digest("\n".join(bank)) != lock["keys"] or len(bank) != 2560:
        raise ValueError("input drift")
    rows = {}
    for t, x in bank.items():
        new, y = ssm_codec.unpack(ssm_codec.pack(t, x))
        if new != t or x.tobytes() != y.tobytes():
            raise ValueError("packet mismatch")
        rows[digest(t)] = y
    return rows, meta


def propose(weights, folder):
    x, meta = sources(folder)
    gen = Expanded(Generator(weights))
    menus = {}
    for k, z in x.items():
        g = gen.propose(z)
        menus[k] = [o["text"] for o in g["options"]] if g["route"] == "event" else []
    texts = sorted({t for m in menus.values() for t in m}, key=digest)
    if any(digest(t) in menus for t in texts):
        raise ValueError("input collision")
    idx = {t: i for i, t in enumerate(texts)}
    save(folder / "menu.json", {k: [idx[s] for s in m] for k, m in menus.items()})
    save(folder / "captions.json", texts)
    batches(folder, "keys", texts)
    lock = {
        "source": meta,
        "feedback": len(texts),
        "deferred": sum(not m for m in menus.values()),
        "menu": sha(folder / "menu.json"),
        "captions": sha(folder / "captions.json"),
        "freeze": sha(folder / "freeze.json"),
    }
    save(folder / "lists.json", lock)
    return lock


def read(folder):
    lock = fixed(folder, "lists")
    for k in ("freeze", "menu", "captions"):
        if sha(folder / (k + ".json")) != lock[k]:
            raise ValueError("receipt " + k)
    texts = fixed(folder, "captions")
    menus = fixed(folder, "menu")
    if (
        len(texts) != lock["feedback"]
        or len(menus) != 2560
        or sorted(set(texts), key=digest) != texts
        or any(
            len(m) not in (0, 13)
            or len(set(m)) != len(m)
            or any(type(i) is not int or not 0 <= i < len(texts) for i in m)
            for m in menus.values()
        )
    ):
        raise ValueError("invalid follow-up menu")
    return {k: [texts[i] for i in ids] for k, ids in menus.items()}


def select(weights, raw, folder):
    x, meta = sources(folder)
    keys, feedback = stream(folder, "keys")
    menus = read(folder)
    p = folder / "q62-presence.npy"
    if (
        meta != fixed(folder, "lists")["source"]
        or list(keys) != fixed(folder, "captions")
        or sha(p) != fixed(folder, "freeze")["gate"]
        or x.keys() != menus.keys()
    ):
        raise ValueError("drift")
    models = readers(weights, raw)
    models["fusion"] = Fusion(weights, raw / "q62.npz", np.load(p, allow_pickle=False))
    models["ungated"] = Fusion(weights, raw / "q62.npz", np.r_[np.zeros(1024), 1.0])
    picks = {}
    gen = Expanded(Generator(weights))
    cache = Frozen(keys)
    for k, row in x.items():
        m = menus[k]
        if not m:
            picks[k] = {a: None for a in ARMS}
            continue
        opts = [{"text": s, "frame": frame(s)} for s in m]
        g = {"route": "event", "options": opts}
        v = np.stack([keys[s] for s in m])
        results = {a: models[a].select(row, g, v) for a in ARMS}
        out = ssm.decode(row, gen, cache, selector=models["fusion"])
        if (
            out["selected"] != results["fusion"]
            or out["verified"]
            or [o["text"] for o in out["options"]] != m
        ):
            raise ValueError("fusion drift")
        picks[k] = {a: int(o["index"]) for a, o in results.items()}
        picks[k]["active"] = results["fusion"].get("proposal_score", 0) >= 0.5
    save(folder / "picks.json", picks)
    save(
        folder / "choices.json",
        {
            "keys": feedback,
            "lists": sha(folder / "lists.json"),
            "picks": sha(folder / "picks.json"),
        },
    )


def evaluate(folder=DEST):
    menus = read(folder)
    picks = fixed(folder, "picks")
    rows = fixed(folder, "panel")
    if (
        menus.keys() != picks.keys()
        or {digest(r["text"]) for r in rows} != menus.keys()
    ):
        raise ValueError("coverage")
    if sha(folder / "panel.json") != fixed(folder, "freeze")["panel"]:
        raise ValueError("panel drift")
    for name in ("lists", "picks"):
        if sha(folder / (name + ".json")) != fixed(folder, "choices")[name]:
            raise ValueError("choices drift")
    out = {}
    passed = True
    order = {}
    for pos in ("clean", "prefix", "suffix"):
        part = [r for r in rows if r["panel"] == pos]
        data = out[pos] = {"n": len(part), "offered": 0, "active": 0}
        counts = {m: Counter() for m in ARMS}
        flags = {m: [] for m in ARMS}
        selected = {m: [] for m in ARMS}
        for r in part:
            g = r["gold"]
            k = digest(r["text"])
            options = [frame(t) for t in menus[k]]
            data["offered"] += g in options
            data["active"] += bool(picks[k].get("active"))
            for m in ARMS:
                j = picks[k][m]
                if (options and (type(j) is not int or not 0 <= j < len(options))) or (
                    not options and j is not None
                ):
                    raise ValueError("invalid pick")
                f = options[j] if j is not None else None
                selected[m].append(f)
                c = counts[m]
                hit = g == f
                correct = f is not None and roles(f) == roles(g)
                c["fact"] += hit
                c["direction"] += correct
                c["polarity"] += f is not None and f["negative"] == g["negative"]
                c["verb"] += f is not None and f["verb"] == g["verb"]
                c["proposed"] += f is not None and f["verb"] == r["proposal"]
                flags[m].append((int(hit), int(correct)))
        for a, b in zip(selected["roles"], selected["fusion"], strict=True):
            if a != b and (a is None or b is None or a != dict(b, verb=a["verb"])):
                raise ValueError("changed nonverb fields")
        data.update({a: dict(c) for a, c in counts.items()})
        if pos == "clean":
            passed &= all(
                counts["fusion"]["fact"] >= counts[m]["fact"]
                for m in ("q56", "matched")
            )
            continue
        if len(part) != 1024 or [r["block"] for r in part] != [
            i // 64 for i in range(1024)
        ]:
            raise ValueError("block coverage")
        data["paired"] = {}
        for m in ("q56", "matched", "q62", "roles"):
            d = np.array(flags["fusion"]) - flags[m]
            fact, direction = contrast(d[:, 0]), contrast(d[:, 1])
            data["paired"][m] = {"fact": fact, "direction": direction}
            if m in ("q56", "matched"):
                passed &= (
                    fact["p"] < 0.05
                    and fact["ci_pp"][0] > 0
                    and direction["ci_pp"][0] > -2
                )
        for name, views in selected.items():
            data[name]["sign_changes"] = sum(
                a != b for a, b in zip(views[::2], views[1::2], strict=True)
            )
            order.setdefault(name, []).append(views)
    out["position_changes"] = {
        m: sum(a != b for a, b in zip(*z, strict=True)) for m, z in order.items()
    }
    out["follow_up_passed"] = passed
    return out
