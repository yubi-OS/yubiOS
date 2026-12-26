"""Blind replay of the immutable Q56 kit on two validation panels."""

import sys
from pathlib import Path

import torch
from q53_data import HERE, load, save, sha
from q55_data import batches, embeddings
from q55_freeze import digest
from q55b_generate import Generator
from q56_lock import D as Q56
from q56_lock import snapshot
from q56_rank import verify_fit
from q56v_factor import rows

D = Q56.parent / "q56v"


def inventory(dest):
    plan = load(D / "protocol.json")
    path = HERE / "q56v_blind.json"
    save(dest / "factor.json", rows())
    if (
        sha(path) != plan["primary"]["sha256"]
        or sha(dest / "factor.json") != plan["factor"]["sha256"]
    ):
        raise ValueError("changed panel")
    texts = sorted(
        [r["text"] for p in (path, dest / "factor.json") for r in load(p)], key=digest
    )
    past = set()
    for name in ("history", "new-lock"):
        past.update(load(Q56 / (name + ".json"))["ordered_lists"])
    past.update(load(Q56 / "mirror-vectors.json")["streams"]["ordered_lists"])
    if (
        len(texts) != 352
        or len(set(texts)) != len(texts)
        or set(map(digest, texts)) & past
    ):
        raise ValueError("overlap")
    return texts


def verify(weights):
    archive = load(Q56 / "history.json")
    for k, h in archive["files"].items():
        if k.endswith(".npz") and sha(weights / k) != h:
            raise ValueError("checkpoint " + k)
    for k, h in archive["code"].items():
        if sha(HERE / k) != h:
            raise ValueError(k)
    return verify_fit(weights)


def returns(groups):
    return sorted(
        {o["text"] for g in groups.values() for o in g["options"]}, key=digest
    )


def prepare(weights, dest):
    torch.set_num_threads(1)
    verify(weights)
    src, meta = embeddings(dest, "source", inventory(dest))
    model = Generator(weights)
    groups = {digest(t): model.propose(v) for t, v in src.items()}
    if any(not 1 <= len(g["options"]) <= 9 for g in groups.values()):
        raise ValueError("list capacity")
    save(dest / "proposals.json", groups)
    strings = returns(groups)
    batches(dest, "feedback", strings)
    save(
        dest / "lists.json",
        {
            "proposals": sha(dest / "proposals.json"),
            "source": meta,
            "rows": len(groups),
            "entries": sum(len(g["options"]) for g in groups.values()),
            "strings": len(strings),
        },
    )
    print(len(src), len(strings))


def collect(dest):
    parent = load(D / "lists.json")
    if sha(dest / "proposals.json") != parent["proposals"]:
        raise ValueError("changed proposal file")
    src, meta = embeddings(dest, "source", inventory(dest))
    groups = load(dest / "proposals.json")
    if meta != parent["source"] or set(groups) != set(map(digest, src)):
        raise ValueError("changed sources")
    cache, batch = embeddings(dest, "feedback", returns(groups))
    seal = snapshot(src, cache, groups)
    seal["batches"] = batch
    return src, groups, cache, seal


if __name__ == "__main__":
    cmd = sys.argv[1]
    weights, dest = map(Path, sys.argv[2:])
    if cmd == "source":
        batches(dest, "source", inventory(dest))
    elif cmd == "prepare":
        prepare(weights, dest)
    elif cmd == "lock":
        save(dest / "streams.json", collect(dest)[-1])
    else:
        raise ValueError(cmd)
