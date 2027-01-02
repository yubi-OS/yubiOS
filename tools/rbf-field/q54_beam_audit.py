"""Feedback audit on captions beyond the first live batch, plus authored controls."""

import hashlib
import sys
from pathlib import Path

import numpy as np
import torch
from q53_data import load, save, sha, vectors
from q54_data import TEST, read
from q54_decoder import decode, metrics, tokens
from q54_feedback import Beam, choose


def inputs(old, root):
    sources = [r["source"] for r in load(root / "decoder-rows.json")[128:256]]
    authored = sorted(
        load(root / "caption-map.json"),
        key=lambda s: hashlib.sha256(s.encode()).digest(),
    )[:64]
    bank = vectors(old, "s")
    bank.update({s: x for k in TEST for s, x in read(root, k).items()})
    return sources + authored, np.stack([bank[s] for s in sources + authored])


def prepare(old, root):
    torch.set_num_threads(1)
    _, x = inputs(old, root)
    path = root / "decoder.npz"
    beam = Beam(path)
    greedy = decode(path, x)
    groups = []
    for a, b in zip(x, greedy, strict=True):
        suggestions = beam(a)
        groups.append([suggestions[0], list(dict.fromkeys([b, *suggestions]))])
    save(root / "beam.json", groups)
    texts = sorted({s for _, group in groups for s in group})
    for j in range(0, len(texts), 160):
        save(root / f"loop{j}.json", texts[j : j + 160])
    print(len(texts))


def run(old, root):
    source, x = inputs(old, root)
    groups = load(root / "beam.json")
    prompts = sorted({s for _, group in groups for s in group})
    bank = {}
    batches = {}
    for j in range(0, len(prompts), 160):
        f = root / f"loop{j}.f32"
        s = load(f.with_suffix(".json"))
        assert prompts[j : j + 160] == s
        bank.update(zip(s, np.fromfile(f, "<f4").reshape(-1, 1024), strict=True))
        batches[f.stem] = [sha(f.with_suffix(".json")), sha(f)]
    decisions = [
        choose(a, g, [bank[s] for s in g]) for a, (_, g) in zip(x, groups, strict=True)
    ]
    save(root / "chosen.json", decisions)

    def report(ix):
        truth = source[ix]
        greedy = [s[0] for _, s in groups[ix]]
        top = [t for t, _ in groups[ix]]
        final = [d["caption"] for d in decisions[ix]]

        def cue(s):
            return bool(
                set(tokens(s))
                & {"no", "not", "never", "neither", "nothing", "nobody", "none"}
            )

        def stats(v):
            m = metrics(truth, v, set())
            return {
                "exact": m["exact"],
                "f1": m["mean_token_f1"],
                "cue_changes": sum(
                    cue(t) != cue(s) for t, s in zip(truth, v, strict=True)
                ),
            }

        return {
            "n": len(truth),
            "greedy": stats(greedy),
            "beam": stats(top),
            "feedback": stats(final),
            "available": sum(
                t in g for t, (_, g) in zip(truth, groups[ix], strict=True)
            ),
            "rescued": sum(
                t == f and t != g for t, f, g in zip(truth, final, greedy, strict=True)
            ),
            "lost": sum(
                t != f and t == g for t, f, g in zip(truth, final, greedy, strict=True)
            ),
            "mean_cosine": float(np.mean([d["cosine"] for d in decisions[ix]])),
        }

    out = {
        "captions": report(slice(None, 128)),
        "authored": report(slice(128, None)),
        "hypotheses": sum(len(g) for _, g in groups),
        "unique": len(prompts),
        "batches": batches,
        "proposal_sha": sha(root / "beam.json"),
        "chosen_sha": sha(root / "chosen.json"),
    }
    print(out["captions"], out["authored"])
    save(root / "feedback.json", out)


if __name__ == "__main__":
    f = prepare if sys.argv[1] == "prepare" else run
    f(*map(Path, sys.argv[2:]))
