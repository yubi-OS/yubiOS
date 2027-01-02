"""Single-input candidate freeze and unlabelled pool decoding for the validation."""

import sys
from pathlib import Path

import torch
from q53_data import load, save, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator
from q56v_acquire import returns, verify
from q57_cache import rank, stream
from q57_return import prepare
from q57_runtime import decode_pool
from q58_blind import ARMS, Bank
from q58v_data import ORIGINAL, D


def inputs(root):
    plan = load(D / "design.json")
    if sha(root / "inputs.json") != plan["hashes"]["inputs"]:
        raise ValueError("pool order")
    pools = load(root / "inputs.json")
    src, source = stream(root, "source")
    notes, window = stream(root, "window")
    if window != load(ORIGINAL / "lists.json")["window"]:
        raise ValueError("window anchors")
    if set(src) != {r[0] for pool in pools for r in pool}:
        raise ValueError("source inventory")
    return pools, src, notes, source, window


def propose(weights, root):
    torch.set_num_threads(1)
    verify(weights)
    _, src, _, source, window = inputs(root)
    model = Generator(weights)
    groups = {digest(t): model.propose(x) for t, x in src.items()}
    save(root / "proposals.json", groups)
    texts = returns(groups)
    batches(root, "feedback", texts)
    info = {
        "source": source,
        "window": window,
        "weights": sha(weights / "direction.npz"),
        "proposals": sha(root / "proposals.json"),
        "options": sum(len(g["options"]) for g in groups.values()),
        "strings": len(texts),
        "design": sha(D / "design.json"),
    }
    save(root / "lists.json", info)
    print(info["options"], len(texts))


def decide(weights, root):
    if sha(root / "lists.json") != sha(D / "lists.json"):
        raise ValueError("unlocked proposals")
    if sha(root / "fit.json") != load(D.parent / "q57/seal.json")["files"]["fit.json"]:
        raise ValueError("changed gain model")
    rank(weights, root)
    pools, src, notes, _, _ = inputs(root)
    generator = Generator(weights)
    selector = verify(weights)
    cache = Bank(stream(root, "feedback")[0])
    fit = load(root / "fit.json")
    picks, groups = load(root / "picks.json"), load(root / "proposals.json")
    blind, selected = [], []
    for pool in pools:
        outputs = {}
        vectors = [src[text] for text, _, _ in pool]
        windows = [(notes[s], notes[c]) if s else None for _, s, c in pool]
        for arm, budget in ARMS.items():
            out = decode_pool(
                vectors,
                generator,
                selector,
                cache,
                fit,
                budget=budget,
                request=windows.__getitem__,
                anchors=notes,
            )
            if len(set(out["bought"])) != budget:
                raise ValueError("changed request budget")
            for (text, _, _), reading in zip(pool, out["readings"], strict=True):
                k = digest(text)
                options = groups[k]["options"]
                if (
                    reading["baseline"] != picks[k]["q56"]
                    or reading["verified"]
                    or options[reading["index"]]["text"] != reading["caption"]
                ):
                    raise ValueError("changed decoding")
                if arm == "bare":
                    selected.append([text, reading["baseline"]])
            outputs[arm] = out
        blind.append(outputs)
    save(root / "blind.json", blind)
    save(root / "selected.json", selected)
    save(
        root / "seal.json",
        {
            k: sha(root / (k + ".json"))
            for k in (
                "design",
                "inputs",
                "lists",
                "proposals",
                "fit",
                "picks",
                "rank",
                "blind",
                "selected",
            )
        },
    )
    print(prepare(weights, root, selected))


if __name__ == "__main__":
    {"propose": propose, "decide": decide}[sys.argv[1]](*map(Path, sys.argv[2:]))
