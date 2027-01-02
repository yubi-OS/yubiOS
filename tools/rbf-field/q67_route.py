"""Post hoc routing diagnostic with unchanged Q65e. Never verify an event from routing."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from q55_generate import ROUTES, evidence
from q55b_generate import alternatives
from q60_acquire import expand
from q63_predicate import extend
from q67_prose import panel
from q67_replay import (
    OUT,
    Q65E,
    AllVerbs,
    Generator,
    Reader,
    archive,
    archive_stream,
    commit,
    frame,
    prompt_list,
    receipt,
    receive,
    return_menus,
    return_requests,
)


def retry(x, gen):
    """Inspect the event runner-up for reports originally routed to prose."""
    s = evidence(x, gen.router)
    if ROUTES[int(s.argmax())] != "prose" or s[0] <= s[2]:
        return []
    base = alternatives(evidence(x, gen.revised), x, gen.roles)
    return [
        o["text"]
        for o in extend(expand({"route": "event", "options": base})["options"])
    ]


def synthetic_safety(base):
    """Count proposals on the entire nonasserted stratum, without treating offers as claims."""
    rows = [r for r in panel() if r["state"] != "asserted"]
    xs = prompt_list("synthetic-scope", [r["text"] for r in rows], None)
    counts = Counter()
    families = {}
    details = []
    for r, x in zip(rows, xs, strict=True):
        route = ROUTES[int(evidence(x, base.router).argmax())]
        extra = bool(retry(x, base))
        detail = {
            "rows": 1,
            "event": int(route == "event"),
            "extra_proposals": int(extra),
        }
        counts.update(detail)
        families.setdefault(r["family"], Counter()).update(detail)
        details.append({"id": r["id"], "route": route, "retry": extra})
    return {"counts": counts, "families": families, "details": details}


def run(args):
    base = Generator(args.weights)
    gen = AllVerbs(base)
    reader = Reader(args.weights)
    source, vectors, *_ = archive.inputs(args.primary, Q65E)
    safety = Counter()
    for r in source:
        if r["type"] not in ("guard", "empty"):
            continue
        if r["facts"]:
            raise ValueError("unexpected asserted control")
        x = vectors[r["text"]]
        safety["rows"] += 1
        safety["event"] += int(
            ROUTES[int(evidence(x, base.router).argmax())] == "event"
        )
        safety["extra_proposals"] += int(bool(retry(x, base)))
    old, x, bank, _ = archive_stream(args.primary, args.weights, True)
    fresh = json.loads((OUT / "challenge.json").read_bytes())
    y = prompt_list("qa", [r["text"] for r in fresh], None)
    # Reuse only the pass A keys on the new reports, never a pass B label or score.
    recent = {}
    for tag in ("ka", "fa"):
        with np.load(OUT / (tag + ".npz"), allow_pickle=False) as z:
            texts = z["texts"].tolist()
        recent.update(zip(texts, prompt_list(tag, texts, None), strict=True))
    panels = {"paired": (x, bank, old), "live-1": (y, recent, fresh)}
    result = {"nonassertions": safety, "synthetic": synthetic_safety(base)}
    for name, (xs, cache, rows) in panels.items():
        menus = {i: m for i, x in enumerate(xs) if (m := retry(x, base))}
        needed = sorted({s for m in menus.values() for s in m} - cache.keys())
        keys = prompt_list(name + "-route", needed, args.prepare)
        if keys is None:
            continue
        cache.update(zip(needed, keys, strict=True))
        decisions = {}
        for i, m in menus.items():
            j, c = archive.choose(xs[i], m, reader, cache)
            decisions[i] = {
                "choice": commit(m, j).record(),
                "menu": m,
                "differences": (c - c[j]).tolist(),
            }
        returns = return_menus(
            base,
            gen,
            sorted({d["choice"]["caption"] for d in decisions.values()}),
            cache,
        )
        further = return_requests(returns, cache)
        feedback = prompt_list(name + "-return", further, args.prepare)
        if feedback is None:
            continue
        cache.update(zip(further, feedback, strict=True))
        answers = receive(reader, returns, cache)
        counts = Counter()
        for i, d in decisions.items():
            target = rows[i]["fact"]
            rec = answers[d["choice"]["caption"]]["committed"]
            counts.update(
                retries=1,
                slots=len(menus[i]),
                offered=int(target in list(map(frame, menus[i]))),
                selected=int(d["choice"]["fields"] == target),
                faithful=int(
                    bool(rec and rec["fields"] == target == d["choice"]["fields"])
                ),
            )
        result[name] = {"counts": counts, "decisions": decisions, "returns": answers}
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("weights", type=Path)
    p.add_argument("primary", type=Path)
    p.add_argument("--prepare", type=Path)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    torch.set_num_threads(1)
    data = run(args)
    print(
        data["nonassertions"],
        {k: v["counts"] for k, v in data.items() if k != "nonassertions"},
    )
    if not args.prepare:
        receipt("route.json.gz", data, args.write)
