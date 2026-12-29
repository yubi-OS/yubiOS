"""Post-trial stress test. Optional sender guard and attribution veto.

No gate or trial reader imports this module. The guard consumes two decisions
on the same menu and the estimated competing predicate mass. The veto sees
source text only. Neither function licenses verification.
"""

import argparse
import re
from pathlib import Path

import numpy as np
import torch
from q53_data import load, sha
from q54_decoder import unit
from q55_freeze import digest
from q64b_panel import accepted
from q65_run import FINAL
from q65_score import compare, prediction, whole
from q65c_calibration_check import verified_inputs
from q65c_evidence import fit, infer

ATTRIBUTION = re.compile(
    r"\b(?:say(?:s|ing)?|said|thinks?|thought|believ(?:e[ds]?|ing)|"
    r"suppos(?:e[ds]?|ing)|suspects?|suspected|reckons?|insists?|"
    r"asserts?|maintains?|contends?|alleges?|conjectures?|speculates?|"
    r"claims?|claiming|reports?|reported|reportedly|accounts?|"
    r"according to|in (?:the|my|our|his|her|their) (?:view|opinion))\b",
    re.IGNORECASE,
)


def guarded(current, stock, mass):
    if current is None or stock is None:
        return current
    if not np.isfinite(mass):
        raise ValueError("nonfinite competition score")
    if mass >= 0.5 and current["actor"] != stock["actor"]:
        return stock
    return current


def projected(current, stock, mass, offered):
    """Keep verb and sign when that complete alternative actually exists."""
    fallback = guarded(current, stock, mass)
    if fallback == current:
        return current
    target = dict(current, actor=stock["actor"], recipient=stock["recipient"])
    return next((f for f in offered if f == target), fallback)


def withhold(text, mentions):
    """Defer on attributed propositions in the same sentence. Never add evidence."""
    held = []
    for m in mentions:
        a, b = m["span"]
        left = max(text.rfind(p, 0, a) for p in ".!?") + 1
        right = min([len(text)] + [i for p in ".!?" if (i := text.find(p, b)) >= 0])
        held.append(bool(ATTRIBUTION.search(text[left:right])))
    return held


def attribution(file):
    data = load(file)
    model = fit()
    out = {"pairs": len(data), "sha256": sha(file)}
    judged = {}
    for key in ("uncertain", "asserted"):

        def truth(r, key=key):
            return [] if key == "uncertain" else [r["fact"]]

        old = new = 0
        judged[key] = []
        for row in data:
            text = row[key]
            events = accepted(infer(model, text))
            keep = withhold(text, events)
            judged[key].append(
                (
                    [m["frame"] for m in events] == truth(row),
                    [m["frame"] for m, v in zip(events, keep, strict=True) if not v]
                    == truth(row),
                )
            )
            old += judged[key][-1][0]
            new += [
                m["frame"] for m, v in zip(events, keep, strict=True) if not v
            ] == truth(row)
        out[key] = {"before": old, "after": new}
    out["both"] = {
        key: sum(
            a[i] and b[i]
            for a, b in zip(judged["uncertain"], judged["asserted"], strict=True)
        )
        for i, key in enumerate(("before", "after"))
    }
    return out


def diagnostic(archive):
    rows, bank, _, _, vectors, _, reader = verified_inputs(archive)
    cuts = load(Path(archive) / "cuts.json")
    groups = {}
    for name in ("request", "agenda", "single", "dual", "empty", "guard"):
        rs = [r for r in rows if r["type"] == name and r.get("view") != "clean"]
        item = groups[name] = {"n": len(rs)}
        before = after = false = direct = 0
        for r in rs:
            t = r["text"]
            events = accepted(cuts[digest(t)]["trace"])
            veto = withhold(t, events)
            candidates = prediction(r, bank, "bound")
            remaining = [f for f, v in zip(candidates, veto, strict=True) if not v]
            before += candidates == r["facts"]
            after += remaining == r["facts"]
            direct += not r["facts"] and any(not v for v in veto)
            false += not r["facts"] and any(remaining)
            if name not in ("request", "agenda", "single"):
                continue
            k = digest(t)
            mass = float(reader._read(unit(vectors[t])[0])[1][40:].sum())
            frames = bank[k]["frames"]
            for arm, stock in [("nine", "stock"), ("q65c", "q56")]:
                frames[arm + "_guard"] = guarded(
                    frames.get(arm), frames.get(stock), mass
                )
                width = 9 if arm == "nine" else 29
                frames[arm + "_projected"] = projected(
                    frames.get(arm), frames.get(stock), mass, bank[k]["offered"][:width]
                )
        if (
            before
            != load(FINAL.root / "results.json")["counts"][name]["source"]["bound"][
                "exact"
            ]
        ):
            raise ValueError("changed unmodified source count")
        item["source"] = {
            "before": before,
            "after": after,
            "false_direct": direct,
            "false_bound": false,
        }
        if name not in ("request", "agenda", "single"):
            continue
        for arm, baseline in [("nine", "stock"), ("q65c", "q56")]:
            test = arm + "_guard"
            stat = item[arm] = {
                a: {
                    m: sum(whole(r, bank, a)[m] for r in rs)
                    for m in ("exact", "direction")
                }
                for a in (arm, test, arm + "_projected", baseline)
            }
            if stat[test]["direction"] != stat[arm + "_projected"]["direction"]:
                raise ValueError("projection changed direction")
            if name != "single":
                for other in dict.fromkeys(("stock", baseline)):
                    stat["vs_" + other] = {
                        m: compare(rs, bank, other, test, m)
                        for m in ("direction", "exact")
                    }
    return groups


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("challenge", type=Path)
    args = p.parse_args()
    torch.set_num_threads(1)
    if {
        "panel": diagnostic(args.archive),
        "challenge": attribution(args.challenge),
    } != load(FINAL.root / "constraints.json"):
        raise ValueError("diagnostic drift")
    print("Reproduced sender and assertion diagnostics")
