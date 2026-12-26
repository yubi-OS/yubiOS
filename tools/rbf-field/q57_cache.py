"""Q57 sealed unaries and transport. Operates offline on checked CLS batches."""

import sys
from pathlib import Path

import numpy as np
import ssm_codec
import ssm_pair
import torch
from q53_data import load, save, sha
from q55_data import batches, embeddings
from q55_freeze import digest
from q55b_generate import Generator, phrase
from q56v_acquire import returns, verify
from q56v_mutex import choose_one
from q57_data import D, inventory


def stream(root, tag):
    files = sorted(
        root.glob(tag + "[0-9]*.json"), key=lambda p: int(p.stem[len(tag) :])
    )
    texts = [s for p in files for s in load(p)]
    if sorted(set(texts), key=digest) != texts:
        raise ValueError(tag + " order")
    return embeddings(root, tag, texts)


def expanded(g):
    """Separate post-lock experiment. Do not modify the original choice list."""
    if g["route"] != "event":
        return g
    f = g["options"][0]["frame"]
    sign = {
        **f,
        "actor": f["recipient"],
        "recipient": f["actor"],
        "negative": not f["negative"],
    }
    return {**g, "options": [*g["options"], {"text": phrase(sign), "frame": sign}]}


def prepare(weights, root):
    torch.set_num_threads(1)
    verify(weights)
    inventory(root)
    if load(root / "design.json") != load(D / "design.json"):
        raise ValueError("fixture drift")
    src, meta = stream(root, "source")
    _, windows = stream(root, "window")
    model = Generator(weights)
    groups = {digest(t): model.propose(v) for t, v in src.items()}
    save(root / "proposals.json", groups)
    texts = returns(groups)
    extras = sorted(
        {
            x["options"][-1]["text"]
            for g in groups.values()
            if (x := expanded(g)) is not g
        }
        - set(texts),
        key=digest,
    )
    batches(root, "feedback", texts)
    batches(root, "extra", extras)
    save(
        root / "lists.json",
        {
            "source": meta,
            "window": windows,
            "weights": sha(weights / "direction.npz"),
            "proposals": sha(root / "proposals.json"),
            "options": sum(len(g["options"]) for g in groups.values()),
            "strings": len(texts),
            "extra": len(extras),
        },
    )
    print(len(texts), len(extras))


def rank(weights, root):
    torch.set_num_threads(1)
    selector = verify(weights)
    groups = load(root / "proposals.json")
    src, meta = stream(root, "source")
    _win, windows = stream(root, "window")
    lock = load(root / "lists.json")
    if (
        lock["source"] != meta
        or lock["window"] != windows
        or lock["proposals"] != sha(root / "proposals.json")
    ):
        raise ValueError("list lock")
    cache, feedback = stream(root, "feedback")
    if returns(groups) != list(cache):
        raise ValueError("feedback order")
    picks = {}
    sse = 0
    for text, x in src.items():
        k = digest(text)
        g = groups[k]
        t, v = ssm_codec.unpack(ssm_codec.pack(text, x))
        if t != text or v.tobytes() != x.tobytes():
            raise ValueError("SSM1")
        items = [o["text"] for o in g["options"]]
        keys = np.stack([cache[s] for s in items])
        r = choose_one(selector, x, g, keys)
        # Text-only S15 return in the fixed bank, including all counterfactual choices.
        r["return"] = [selector.select(y, g, keys)["index"] for y in keys]
        picks[k] = r
        caption = items[r["q56"]]
        if len(ssm_pair.texts(text, caption)) == 2:
            p, h, b = ssm_pair.read_pair(
                ssm_pair.write_pair(text, caption, {text: x, caption: cache[caption]})
            )
            if (
                (p, h) != (text, caption)
                or b[p].tobytes() != x.tobytes()
                or b[h].tobytes() != cache[h].tobytes()
            ):
                raise ValueError("SSE1")
            sse += 1
    save(root / "picks.json", picks)
    save(
        root / "rank.json",
        {
            "lists": sha(root / "lists.json"),
            "feedback": feedback,
            "picks": sha(root / "picks.json"),
            "ssm1": len(src),
            "sse1": sse,
            "returns": sum(len(p["return"]) for p in picks.values()),
            "unchanged": sum(
                j == i for p in picks.values() for i, j in enumerate(p["return"])
            ),
        },
    )


def expand_rank(weights, root):
    if sha(root / "picks.json") != load(root / "rank.json")["picks"]:
        raise ValueError("base not frozen")
    src, _ = stream(root, "source")
    cache, _ = stream(root, "feedback")
    extra, meta = stream(root, "extra")
    if set(extra) & set(cache):
        raise ValueError("overlap")
    cache.update(extra)
    model = verify(weights)
    proposals = load(root / "proposals.json")
    choices = {}
    for t, x in src.items():
        group = expanded(proposals[digest(t)])
        vectors = np.stack([cache[o["text"]] for o in group["options"]])
        i = model.select(x, group, vectors)["index"]
        j = model.select(vectors[i], group, vectors)["index"]
        choices[digest(t)] = [i, j]
    save(root / "expanded.json", choices)
    save(root / "more.json", {"extra": meta, "expanded": sha(root / "expanded.json")})


if __name__ == "__main__":
    {"prepare": prepare, "rank": rank, "expand": expand_rank}[sys.argv[1]](
        *map(Path, sys.argv[2:])
    )
