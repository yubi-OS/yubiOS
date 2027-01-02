"""Compare source proposals on earlier panels used during development.

Run against the extracted primary and confirmation kits. This is a direct
scope diagnostic only. No new result here counts as prospective validation.
"""

import argparse
from collections import Counter
from pathlib import Path

import q65_run
import q65d_recovery
from q53_data import load, save
from q55_freeze import digest
from q64b_panel import accepted
from q65d_evidence_test import TRIPLE, _split
from q65d_replay import ROOT, checkpoints


def audit(kit, trial):
    checkpoints(kit, trial)
    model = q65d_recovery.fit()
    archived = load(kit / "cuts.json")
    counts = {}
    for r in load(kit / "panel.json"):
        text = r["text"]
        before = accepted(archived[digest(text)]["trace"])
        after = accepted(q65d_recovery.infer(model, text))
        x = [m["frame"] for m in before] == r["facts"]
        y = [m["frame"] for m in after] == r["facts"]
        g = r["type"] + ("_clean" if r.get("view") == "clean" else "")
        counts.setdefault(g, Counter()).update(
            n=1,
            before=int(x),
            after=int(y),
            lost=int(x and not y),
            repaired=int(y and not x),
            false_alarm=int(not r["facts"] and bool(after)),
        )
    rows = load(kit / "warrants.json")
    predictions = {
        r[c]: [m["frame"] for m in accepted(q65d_recovery.infer(model, r[c]))]
        for r in rows
        for c in TRIPLE
    }
    return {"main": counts, "evidence": _split(rows, predictions, TRIPLE)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=Path)
    parser.add_argument("confirmation", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = {
        "primary": audit(args.primary, q65_run.Q65D),
        "confirmation": audit(args.confirmation, q65_run.D_CONFIRM),
    }
    if args.output:
        save(args.output, report)
    elif report != load(ROOT / "recovery-audit.json"):
        raise ValueError("recovery diagnostic drift")
