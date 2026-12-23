"""Post-study repair of detected channel errors only. No gold labels or opposite row."""

import sys
from pathlib import Path
from transport_data import ROOT, PANELS, data, inputs, r, load, surfaces
from transport_roles import read


def alternatives(t):
    a, v, b = t
    active, passive = surfaces(t)[:2]
    return [
        f"{a} is the one who {v} {b}.",
        f"{b} is the one whom {a} {v}.",
        f"Who {v} {b}? {a}.",
        f"Whom does {a} {'teach' if v=='teaches' else v[:-1]}? {b}.",
        f"{a} {v} {b}. The actor is {a}.",
        f"{passive} {active}",
        f"{a} {v} {b}. The subject is {a} and the object is {b}.",
        f"Subject: {a}. Verb: {v}. Object: {b}.",
    ]


def choose(t, options, readings):
    return next((s for s, z in zip(options, readings, strict=True) if z == t), None)


def run(stage, dest):
    reader = r.Reader()
    original = load("readback")
    requested = []
    conflicts = []
    for panel in PANELS:
        qs, _, _, A, names = inputs(panel)
        rows = data.read(ROOT / (panel + "-decisions.json"))
        for i, (q, row) in enumerate(zip(qs, rows, strict=True)):
            assert data.digest(q.encode()) == row["hash"]
            t = row["proposals"]["full"]
            if not t or read(reader, original[row["text"]["full"]], names, A)[0] == t:
                continue
            candidates = alternatives(t)
            requested.extend(candidates)
            conflicts.append((panel, i, t, candidates, names, A))
    unique = list(dict.fromkeys(requested))
    if stage == "prepare":
        data.save(dest / "retry.json", unique)
        print(len(conflicts), len(unique))
        return
    bank = load("retry", unique)
    decisions = []
    for panel, i, t, candidates, names, A in conflicts:
        trial = [read(reader, bank[s], names, A)[0] for s in candidates]
        decisions.append(
            dict(
                panel=panel,
                i=i,
                proposal=t,
                trial=trial,
                text=choose(t, candidates, trial),
            )
        )
    chosen = list(dict.fromkeys(z["text"] for z in decisions if z["text"]))
    if stage == "predict":
        data.save(ROOT / "retry-decisions.json", decisions)
        data.save(dest / "recheck.json", chosen)
        print(len(chosen))
        return
    assert stage == "score" and decisions == data.read(ROOT / "retry-decisions.json")
    checks = load("recheck", chosen)
    for z, (_, _, _, _, names, A) in zip(decisions, conflicts, strict=True):
        audit = data.read(ROOT / (z["panel"] + "-audit.json"))[z["i"]]
        z["expected"] = audit["expected"]
        z["pooled"], z["nearest"] = (
            read(reader, checks[z["text"]], names, A) if z["text"] else (None, None)
        )
    data.save(ROOT / "retry-audit.json", decisions)
    for z in decisions:
        print(z["panel"], z["i"], z["text"], z["pooled"], z["expected"])


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
