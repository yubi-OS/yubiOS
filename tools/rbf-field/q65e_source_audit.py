"""Q65e direct source diagnostics on already studied data only.

Pass extracted Q65d primary, confirmation, recovery and validation directories
in that order. No selector, embedding, membership or delivery claim is tested.
"""

import argparse
import json
from pathlib import Path

import q64b_panel
import q65d_recovery
import q65e_source
from q53_data import load, save, sha
from q64b_panel import accepted
from q65_run import DEFAULT, Q65B, Q65C
from q65d_evidence_test import TRIPLE, _split
from q65d_panel import ROOT

PANELS = ("primary", "confirmation", "recovery", "validation")


def _earlier(path):
    """Check the same negative evidence challenge used in the Q65d trials."""
    controls = list(q64b_panel.rows())
    for p in (
        DEFAULT.root / "panel.json",
        DEFAULT.root / "guarded-panel.json",
        Q65B.root / "panel.json",
    ):
        controls.extend(load(p))
    for name, root, manifest, key in (
        ("old-evidence", Q65B.root, "scope-check", "challenge"),
        ("previous", Q65C.root, "inventory", "panel"),
        ("second", Q65C.root, "scope-lock", "challenge"),
        ("third", Q65C.root, "evidence-lock", "challenge"),
        ("joint", Q65C.root / "confirmation", "inventory", "panel"),
        ("final", Q65C.root / "final", "inventory", "panel"),
    ):
        file = path / (name + ".json")
        if sha(file) != load(root / (manifest + ".json"))[key]:
            raise ValueError("changed archive " + name)
        controls.extend(load(file))
    negative = [r["text"] for r in controls if r["type"] in ("guard", "empty")]
    if len(negative) != 1304:
        raise ValueError("incomplete historical controls")
    return negative


def _predict(model, text, reader):
    return [m["frame"] for m in accepted(reader.infer(model, text))]


def _triplets(model, rows):
    summary = {}
    for key, reader in (("recovery", q65d_recovery), ("q65e", q65e_source)):
        outcomes = {r[k]: _predict(model, r[k], reader) for r in rows for k in TRIPLE}
        summary[key] = _split(rows, outcomes, TRIPLE)
        hits = [
            outcomes[r["asserted"]] == [r["fact"]]
            and not outcomes[r["uncertain"]]
            and not outcomes[r["unrelated"]]
            for r in rows
        ]
        if key == "recovery":
            before = hits
        else:
            summary["repairs"] = sum(
                b and not a for a, b in zip(before, hits, strict=True)
            )
            summary["losses"] = sum(
                a and not b for a, b in zip(before, hits, strict=True)
            )
    return summary


def audit(paths):
    model = q65e_source.fit()
    earlier = _earlier(paths[0])
    result = {
        "earlier_controls": {
            "n": len(earlier),
            "false_alarm": sum(bool(_predict(model, t, q65e_source)) for t in earlier),
        }
    }
    for name, folder in zip(PANELS, paths, strict=True):
        root = ROOT if name == "primary" else ROOT / name
        manifest = load(root / "inventory.json")
        if (
            sha(folder / "warrants.json") != manifest["archive"]["warrants.json"]
            or sha(folder / "panel.json") != manifest["panel"]
        ):
            raise ValueError("changed Q65d panel")
        rows = load(folder / "warrants.json")
        panel = load(folder / "panel.json")
        if len(rows) != 48 or len(panel) != 1960:
            raise ValueError("incomplete Q65d panel")
        result[name] = _triplets(model, rows)
        before = after = repairs = losses = false_alarm = controls = changes = 0
        for r in panel:
            a, b = (
                _predict(model, r["text"], reader)
                for reader in (q65d_recovery, q65e_source)
            )
            left, right = a == r["facts"], b == r["facts"]
            changes += a != b
            before += left
            after += right
            repairs += right and not left
            losses += left and not right
            if r["type"] in ("guard", "empty"):
                controls += 1
                false_alarm += bool(b)
        if controls != 176:
            raise ValueError("incomplete negative controls")
        result[name]["main"] = {
            "n": len(panel),
            "before": before,
            "after": after,
            "changed": changes,
            "repairs": repairs,
            "losses": losses,
            "controls": controls,
            "false_alarm": false_alarm,
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=4, required=True, metavar=PANELS)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit(args.private)
    if args.output:
        save(args.output, report)
    elif report != load(ROOT.parent / "q65e" / "source-audit.json"):
        raise ValueError("source audit drift")
    print(json.dumps(report["earlier_controls"]))
    for key in PANELS:
        v = report[key]
        print(
            key,
            v["main"],
            v["recovery"]["all"]["complete"],
            v["q65e"]["all"]["complete"],
            v["q65e"]["all"]["uncertain"]["false_alarm"],
            v["q65e"]["all"]["unrelated"]["false_alarm"],
        )
