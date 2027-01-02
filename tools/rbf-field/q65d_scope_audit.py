"""Retrospective source-only checks on the original claims after the complement change."""

import argparse
from pathlib import Path

import q65d_complement
import q65d_evidence_test as ev
import q65d_source
from q53_data import load, save
from q64b_panel import accepted
from q65d_replay import ROOT, checkpoints


def audit(kit):
    checkpoints(kit)
    primary = load(kit / "panel.json")
    result = {}
    for reader in (q65d_source, q65d_complement):
        model = reader.fit()

        def decode(text, model=model, reader=reader):
            return [m["frame"] for m in accepted(reader.infer(model, text))]

        judged = {}
        for r in primary:
            key = r["type"]
            if key in ("agenda", "request") and r.get("view") == "clean":
                key += "_clean"
            judged.setdefault(key, []).append(decode(r["text"]) == r["facts"])
        for tag, conditions in (("warrants", ev.TRIPLE), ("attribution", ev.PAIR)):
            items = load(kit / (tag + ".json"))
            for c in conditions:
                judged[tag + "_" + c] = [
                    decode(r[c]) == ([r["fact"]] if c == "asserted" else [])
                    for r in items
                ]
            judged[tag + "_complete"] = [
                all(z)
                for z in zip(*(judged[tag + "_" + c] for c in conditions), strict=True)
            ]
        if reader == q65d_source:
            original = judged
            continue
        for k, after in judged.items():
            before = original[k]
            result[k] = {
                "n": len(after),
                "before": sum(before),
                "after": sum(after),
                "regressions": sum(
                    a and not b for a, b in zip(before, after, strict=True)
                ),
                "repairs": sum(b and not a for a, b in zip(before, after, strict=True)),
            }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit(args.private)
    if args.output:
        save(args.output, report)
    elif report != load(ROOT / "scope-audit.json"):
        raise ValueError("scope audit drift")
