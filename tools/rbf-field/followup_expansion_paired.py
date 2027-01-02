"""OMN-275 follow-up. Require both directions for predicted verb/polarity pairs."""

import argparse
from itertools import product
from pathlib import Path

import numpy as np
from followup_expansion_plan import HISTORICAL, ROOT, VERBS, policy
from q53_data import load, save
from q54_decoder import unit
from q55_frames import PAST
from q55b_generate import PART
from q65_panel import signature
from q65e_panel import history
from q65e_reader import fields

PAIRED = ROOT / "paired"


def dyad(f):
    return tuple(sorted((f["actor"], f["recipient"])))


def gate(reader, x, narrow, frames):
    target = fields(reader.construction, unit(x)[0])[2]
    reason = policy(narrow, frames, target)
    if reason != "retain":
        return reason
    # Check BOTH orientations independently. The restricted choice can already
    # have the wrong actor when the alternate verb was only offered one way.
    chosen = narrow["frame"]
    forecast = dict(
        chosen,
        verb=VERBS[int(np.argmax(target[:6]))],
        negative=bool(narrow["sign_margin"] > 0),
    )
    for f in (forecast, chosen):
        reverse = dict(f, actor=f["recipient"], recipient=f["actor"])
        if reverse not in frames:
            return "one_sided"
    return "retain"


def render(f, form):
    a, b, n, item, v = (f[k] for k in ("actor", "recipient", "count", "item", "verb"))
    active = "did not " + v if f["negative"] else PAST[v]
    part = ("not " if f["negative"] else "") + PART[v]
    return (
        f"One detail is clear from the packing list. {a} {active} {n} {item} to {b}.",
        f"On the exchange floor, {a}, the vendor, {active} {b} {n} {item}.",
        f"In the annex, the {n} {item} were {part} by {a} to {b}.",
        f"{b}, the visiting archivist, was {part} {n} {item} by {a}.",
    )[form]


def panel(primary):
    texts, previous = history(primary)
    old, seen = set(texts), set(previous)
    for r in load(primary / "panel.json"):
        old.add(r["text"])
        seen.update(map(signature, r["facts"]))
    held = set()
    for r in load(ROOT / "panel.json"):
        old.add(r["text"])
        held.add(dyad(r["fact"]))
        seen.add(signature(r["fact"]))
    trial = HISTORICAL.parent / "q66c/trial"
    old.update(load(trial / "reports.json"))
    for name in (
        "q66b/trial-labels",
        "q66c/trial/reports-gold",
        "q66d/routing-panel",
        "q66d/transfer-panel",
    ):
        seen.update(
            signature(r["fact"]) for r in load(HISTORICAL.parent / (name + ".json"))
        )
    rows = []
    for r in load(trial / "reports-gold.json"):
        f = r["fact"]
        if dyad(f) in held:
            continue
        k = len(rows) // 12
        family = ("request", "agenda")[k % 2]
        i = k // 2
        form = i % 4
        before = bool(i // 4 % 2)
        for j in range(6):
            verb = VERBS[(k + j) % 6]
            facts = [
                dict(f, actor=a, recipient=b, negative=negative, verb=verb)
                for (a, b), negative in product((dyad(f), dyad(f)[::-1]), (False, True))
            ]
            if not any(signature(g) in seen for g in facts):
                break
        else:
            continue
        held.add(dyad(f))
        rival = VERBS[(VERBS.index(verb) + 1 + k % 5) % 6]
        for g in facts:
            event = render(g, form)
            for view, adv in (
                ("clean", ""),
                ("neutral", "eventually"),
                ("cue", "never"),
            ):
                extra = (
                    f"The board {adv} took up the request to {rival} additional {g['item']}."
                    if family == "request"
                    else f"A plan to {rival} spare {g['item']} was {adv} added to the agenda."
                )
                text = (
                    event
                    if view == "clean"
                    else " ".join([extra, event] if before else [event, extra])
                )
                if text in old:
                    raise ValueError("duplicate")
                old.add(text)
                rows.append(
                    {
                        "family": family,
                        "block": i,
                        "form": form,
                        "view": view,
                        "before": before,
                        "text": text,
                        "fact": g,
                    }
                )
        if len(rows) == 384:
            break
    if len(rows) != 384 or len(held) != 64:
        raise ValueError("not enough distinct dyads")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("primary", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    reports = panel(args.primary)
    if args.write:
        save(PAIRED / "panel.json", reports)
    elif load(PAIRED / "panel.json") != reports:
        raise ValueError("changed reports")
    print(len(reports), "follow-up reports verified")
