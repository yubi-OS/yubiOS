"""Score the immutable call sheet by claim. No learning or ranking across queries."""

import sys
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_data import TEST, D, panel, triplet
from q54_freeze import key


def scorecard(p):
    n = len(p)
    y = p.argmax(2)
    matrix = np.array([np.bincount(a, minlength=3) for a in y.T])
    right = y == np.arange(3)
    f1 = 2 * np.diag(matrix) / (n + matrix.sum(0))
    m = np.log(np.clip(p[:, :, 1], 1e-300, 1)) - np.log(np.clip(p[:, :, 2], 1e-300, 1))
    return {
        "claims": n,
        "confusion": matrix.tolist(),
        "accuracy": float(right.mean()),
        "macro_f1": float(f1.mean()),
        "cu": float(right[:, 1:].mean()),
        "both": int(right[:, 1:].all(1).sum()),
        "triples": int(right.all(1).sum()),
        "correct_order": int((m[:, 1] > m[:, 2]).sum()),
        "ties": int((m[:, 1] == m[:, 2]).sum()),
    }


def compare(p, b, panels):
    # Resample an entire three-passage block at a time within each panel.
    rng = np.random.default_rng(5402)
    good = p.argmax(2) == np.arange(3)
    base = b.argmax(2) == np.arange(3)
    delta = good[:, 1:].mean(1) - base[:, 1:].mean(1)
    boot = np.zeros(10000)
    for k in sorted(set(panels)):
        d = delta[np.array(panels) == k]
        boot += rng.choice(d, (10000, len(d))).sum(1)
    return {
        "gain": float(delta.mean()),
        "ci": np.quantile(boot / len(p), [0.025, 0.975]).tolist(),
        "rescues": (good & ~base).sum(0).tolist(),
        "losses": (base & ~good).sum(0).tolist(),
    }


def run(root):
    assert sha(root / "calls.json") == load(D / "seal.json")["calls"]
    calls = load(root / "calls.json")
    arms = list(next(iter(calls.values())))
    flagged = {r["id"] for r in load(root / "review.json")}
    groups = [(k, r) for k in TEST for r in panel(k)]

    def group(subset):
        keys = [k for k, r in subset]
        probs = {
            a: np.array(
                [[calls[key(p, h)][a] for p, h in triplet(r)] for _, r in subset]
            )
            for a in arms
        }
        for v in probs.values():
            assert np.all(v >= 0) and np.allclose(v.sum(2), 1)
        return {
            "scores": {a: scorecard(p) for a, p in probs.items()},
            "vs": {
                a: compare(probs["contrast"], p, keys)
                for a, p in probs.items()
                if a != "contrast"
            },
        }

    out = {k: group([g for g in groups if g[0] == k]) for k in TEST}
    out["pooled"] = group(groups)
    out["omit_flagged"] = group([g for g in groups if g[1]["id"] not in flagged])
    out["skills"] = {}
    for k in TEST:
        for skill in sorted({r["skill"] for name, r in groups if name == k}):
            a = group([g for g in groups if g[0] == k and g[1]["skill"] == skill])
            out["skills"][k + "/" + skill] = {
                s: a["scores"][s] for s in ("adapter", "contrast")
            }
    rows = []
    for _, r in groups:
        for i, (p, h) in enumerate(triplet(r)):
            s = calls[key(p, h)]
            rows.append(
                {
                    "id": r["id"],
                    "skill": r["skill"],
                    "claim": h,
                    "passage": p,
                    "y": i,
                    "base": int(np.argmax(s["adapter"])),
                    "model": int(np.argmax(s["contrast"])),
                }
            )
    save(root / "rows.json", rows)
    save(root / "results.json", out)
    for k in [*TEST, "pooled", "omit_flagged"]:
        print(k, out[k]["vs"]["adapter"])
        for arm, s in out[k]["scores"].items():
            if k == "pooled" or arm in ("adapter", "contrast"):
                print(
                    arm,
                    s["confusion"],
                    *(
                        round(s[i], 4)
                        for i in ("cu", "macro_f1", "both", "triples", "correct_order")
                    ),
                )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
