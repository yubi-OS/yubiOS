"""Recheck non-event traffic with the shipping Q55b runtime, using only generated strings."""

import sys
from pathlib import Path

import torch
from q53_adapt import spans
from q53_data import load, save
from q54_data import triplet
from q55_audit import open_world, text_metrics
from q55_data import batches, embeddings, panels
from q55_freeze import all_candidates, digest, sources
from q55_generate import select
from q55b_generate import Generator
from q55b_run import old_cache


def state(old, prior, root):
    texts, source, _ = sources(old, prior, root)
    a, b, c = panels()
    fresh = {r["text"] for r in a + b}
    prose = {s for row in c for pair in triplet(row) for s in pair}
    caption = set(texts) - fresh - prose
    assert len(caption) == len(prose) == 128
    original = load(root / "proposals.json")
    first = {s: o["q55"] for s, o in zip(texts, original, strict=True)}
    cache = old_cache(root)
    old = set(cache)
    new = sorted(set(all_candidates(load(root / "revision-proposals.json"))) - old)
    extra, manifest = embeddings(root, "verify", new)
    if manifest != load(root / "replication-seal.json")["verify"]:
        raise ValueError("changed cache")
    cache.update(extra)
    return source, c, sorted(prose), sorted(caption), first, cache


def prepare(old, prior, root):
    torch.set_num_threads(1)
    src, _, prose, caption, initial, cache = state(old, prior, root)
    revised = Generator(root)
    groups = {digest(s): revised.propose(src[s]) for s in prose + caption}
    assert all(groups[digest(s)] == initial[s] for s in caption)
    assert all(groups[digest(s)]["route"] == initial[s]["route"] for s in prose)
    save(root / "again-choices.json", groups)
    required = sorted(
        {
            t
            for q in groups.values()
            for o in q["options"]
            for t in [o["text"], *spans(o["text"])]
        }
        - set(cache)
    )
    save(root / "again-needed.json", required)
    print(len(required))
    batches(root, "check", required)


def score(old, prior, root):
    src, rs, prose, caption, _first, cache = state(old, prior, root)
    groups = load(root / "again-choices.json")
    required = load(root / "again-needed.json")
    manifest = {}
    if required:
        more, manifest = embeddings(root, "check", required)
        cache.update(more)
    new = {}
    for t in prose + caption:
        p = groups[digest(t)]
        new[t] = select(src[t], p, [cache[o["text"]] for o in p["options"]])
    prev = load(root / "returns.json")
    assert all(new[t] == prev[digest(t)]["q55"] for t in caption)
    methods = {
        "q54": {t: prev[digest(t)]["q54"]["caption"] for t in prose},
        "q55_first": {t: groups[digest(t)]["options"][0]["text"] for t in prose},
        "q55": {t: new[t]["caption"] for t in prose},
    }
    stats, predictions = open_world(old, prior, rs, src, cache, methods)
    summary = {
        "changed_captions": 0,
        "changed_open_returns": sum(
            prev[digest(t)]["q55"]["caption"] != new[t]["caption"] for t in prose
        ),
        "extra": manifest,
        "open_text": text_metrics(prose, list(methods["q55"].values()), src, cache),
        "open_judgments": stats,
        "open_returns": [
            {"input": t, "output": new[t]["caption"], "route": new[t]["route"]}
            for t in prose
        ],
        "open_predictions": predictions,
    }
    print(summary["changed_open_returns"], summary["open_text"], stats["q55"])
    save(root / "regression.json", summary)


if __name__ == "__main__":
    {"prepare": prepare, "score": score}[sys.argv[1]](*map(Path, sys.argv[2:]))
