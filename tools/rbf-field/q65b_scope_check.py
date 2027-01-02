"""Recount the frozen Q65b source veto and an independent, source-only panel."""

from collections import Counter
from pathlib import Path

import q65b_evidence
import q65b_source
from q53_data import load, save, sha
from q64b_panel import accepted
from q65b_panel import ROOT, history, signature

PANEL = "e203b5980f1c361cd2d84d0aaaf26d0efa6006842cfb34c45284da99eb49f6ee"
VETO = "1f728ea49a55b1f33d9de4c3fc4040556e1b23e207b4e5f4ad46c20189539361"


def run(folder, file):
    if sha(file) != PANEL or sha(Path(q65b_evidence.__file__)) != VETO:
        raise ValueError("changed scope test or reader")
    challenge = load(file)
    old = load(ROOT / "panel.json")
    texts, seen = history()
    seen = seen | {signature(f) for r in old for f in r["facts"]}
    fresh = {r["text"] for r in challenge}
    if (
        len(fresh) != len(challenge)
        or fresh & (texts | {r["text"] for r in old})
        or any(signature(f) in seen for r in challenge for f in r["facts"])
    ):
        raise ValueError("evidence overlap")
    model = q65b_source.fit()
    results = {}
    for name, rows in (("q65b", old), ("fresh", challenge)):
        metrics = {}
        for r in rows:
            text = r["text"]
            before = q65b_source.infer(model, text)
            after = q65b_evidence.infer(model, text)
            for a, b in zip(before, after, strict=True):
                if a != b and (
                    a["scope"] != "asserted"
                    or b["scope"] != "defer"
                    or a["frame"] != b["frame"]
                ):
                    raise ValueError("veto changed a frame or promoted a premise")
            pred, guarded = ([m["frame"] for m in accepted(t)] for t in (before, after))
            g = r["facts"]
            score = metrics.setdefault(r["type"], Counter())
            score.update(
                n=1,
                original=int(pred == g),
                veto=int(guarded == g),
                repairs=int(pred != g == guarded),
                losses=int(pred == g != guarded),
                false_before=int(not g and bool(pred)),
                false_after=int(not g and bool(guarded)),
            )
        results[name] = metrics
    save(
        folder / "scope-check.json",
        {"challenge": PANEL, "reader": VETO, "panels": results},
    )
    return results
