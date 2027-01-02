"""OMN-275 precommit. Fresh wording and held-out verb combinations on known dyads."""

import argparse
from itertools import product
from pathlib import Path

import numpy as np
from q53_data import load, save
from q54_decoder import unit
from q55_frames import PAST
from q55b_generate import PART
from q65_panel import signature
from q65e_panel import ROOT as HISTORICAL
from q65e_panel import history
from q65e_reader import fields

ROOT = HISTORICAL.parent / "followup/expansion"
VERBS = tuple(PAST)


def render(f, form):
    a, b, n, item, v = (f[k] for k in ("actor", "recipient", "count", "item", "verb"))
    active = "did not " + v if f["negative"] else PAST[v]
    part = ("not " if f["negative"] else "") + PART[v]
    return (
        f"According to the amended ledger, {a} {active} {n} {item} to {b}.",
        f"It was {a} who {active} {b} the {n} {item}.",
        f"The return slip confirms that {n} {item} were {part} to {b} by {a}.",
        f"The final minutes establish that {b} was {part} {n} {item} by {a}.",
    )[form]


def panel(primary):
    texts, previous = history(primary)
    old, seen = set(texts), set(previous)
    original = load(primary / "panel.json")
    for r in original:
        old.add(r["text"])
        seen.update(map(signature, r["facts"]))
    for name in ("q66b/trial-labels", "q66c/trial/reports-gold", "q66d/routing-panel", "q66d/transfer-panel"):
        seen.update(signature(r["fact"]) for r in load(HISTORICAL.parent / (name + ".json")))
    rows = []
    for r in original:
        family = r["type"]
        if family not in ("request", "agenda") or r["view"] != "clean":
            continue
        i = r["block"]
        form = i % 4
        if r["form"] != form or r["flip"] or r["facts"][0]["negative"]:
            continue
        f = r["facts"][0]
        for offset in range(6):
            v = VERBS[(i + offset + (family == "request")) % 6]
            facts = [
                dict(f, verb=v, actor=pair[0], recipient=pair[1], negative=neg)
                for pair, neg in product(((f["actor"], f["recipient"]), (f["recipient"], f["actor"])), (False, True))
            ]
            if not any(signature(g) in seen for g in facts):
                break
        else:
            raise ValueError("no available verb")
        seen.update(map(signature, facts))
        before = bool(i // 4 % 2)
        rival = VERBS[(VERBS.index(v) + 1 + i % 5) % 6]
        for g in facts:
            event = render(g, form)
            for view, adv in (("clean", ""), ("neutral", "also"), ("cue", "never")):
                background = (
                    f"The request to {rival} extra {f['item']} was {adv} put to a vote."
                    if family == "request"
                    else f"The committee {adv} considered a motion to {rival} more {f['item']}."
                )
                text = event if view == "clean" else " ".join([background, event] if before else [event, background])
                if text in old:
                    raise ValueError("duplicate report")
                old.add(text)
                rows.append(dict(family=family, block=i, form=form, before=before, view=view, fact=g, text=text))
    if len(rows) != 384:
        raise ValueError("panel count drift")
    return rows


def policy(narrow, frames, target):
    """Decide from prefix-only quantities before any extension scores exist."""
    if len(frames) != 9 or narrow["frame"] != frames[narrow["index"]]:
        raise ValueError("invalid prefix")
    if narrow["reason"] != "field-fusion":
        return "anchor"
    if narrow["proposal_score"] >= 0.5:
        return "competition"
    desired = dict(narrow["frame"], verb=VERBS[int(np.argmax(target[:6]))],
                   negative=bool(narrow["sign_margin"] > 0))
    return "retain" if desired in frames else "unsupported"


def gate(reader, x, narrow, frames):
    return policy(narrow, frames, fields(reader.construction, unit(x)[0])[2])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("primary", type=Path)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    rows = panel(args.primary)
    if args.write:
        save(ROOT / "panel.json", rows)
    elif load(ROOT / "panel.json") != rows:
        raise ValueError("panel changed")
    print(len(rows), "reports verified")
