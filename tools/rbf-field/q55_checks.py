"""Independent geometry, refusal coverage, and reversal controls on sealed choices."""

import sys
from pathlib import Path

import numpy as np
from q53_data import load, save
from q55_audit import collect, parse
from q55_contrasts import summarize
from q55_data import panels
from q55_frames import fact
from q55_freeze import digest
from ssm import eligible


def run(old, prior, root):
    groups, bank, cache, _maps = collect(old, prior, root)
    picks = load(root / "returns.json")
    grid, phrases, open_rows = panels()
    open_text = [
        {"text": r[k]}
        for r in open_rows
        for k in ("claim", "support", "conflict", "missing")
    ]
    remaining = set(groups) - {r["text"] for r in grid + phrases + open_text}
    calls = 0
    for t, arms in groups.items():
        for k, g in arms.items():
            x = bank[t].astype(float)
            items = g["options"]
            all_scores = []
            for o in items:
                y = cache[o["text"]].astype(float)
                all_scores.append(
                    float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y)))
                )
            choice = picks[digest(t)][k]
            assert all_scores.index(max(all_scores)) == choice["index"]
            assert abs(choice["cosine"] - max(all_scores)) < 1e-10
            calls += 1
    out = {"independent_choices": calls}
    for name, rs in [
        ("factorial", grid),
        ("phrases", phrases),
        ("open", open_text),
        ("captions", [{"text": s} for s in sorted(remaining)]),
    ]:
        matched = correct = hit = available = reverse_extra = 0
        guarded = []
        for row in rs:
            t = row["text"]
            choice = picks[digest(t)]["q55"]
            keep = eligible(choice)
            matched += int(keep)
            correct += int(keep and choice["caption"] == t)
            guarded.append(choice["frame"] if keep else None)
            opts = groups[t]["q55"]["options"]
            if name in ("factorial", "phrases"):
                y = fact(row)
                hit += int(keep and choice["frame"] == y)
                if groups[t]["q55"]["route"] == "event":
                    for o in opts:
                        assert parse(o["text"]) == o["frame"]
                    available += int(any(o["frame"] == y for o in opts[::2]))
                    reverse_extra += int(
                        any(o["frame"] == y for o in opts)
                        and not any(o["frame"] == y for o in opts[::2])
                    )
        d = {"total": len(rs), "accepted": matched, "accepted_verbatim": correct}
        if name in ("factorial", "phrases"):
            d.update(
                accepted_frame_exact=hit,
                preferred_orientation_available=available,
                extra_from_explicit_reversal=reverse_extra,
            )
        if name == "factorial":
            measures = summarize(rs, guarded)["judgments"]
            d.update(
                ledger_attempted=measures["n"] - measures["unavailable"],
                ledger_correct=measures["correct"],
            )
            reversed_all = [
                {**fact(r), "actor": r["recipient"], "recipient": r["actor"]}
                for r in rs
            ]
            out["systematic_reversal"] = summarize(rs, reversed_all)
        out[name] = d
        print(name, d)
    save(root / "checks.json", out)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
