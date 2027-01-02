"""Reproduce one-endpoint calls from the shipped code before evaluating any pair."""

import sys
from pathlib import Path

import numpy as np
import ssm
import ssm_codec
import torch
from q53_data import HERE, load, save, sha
from q55_freeze import digest
from q55b_generate import Generator
from q56v_acquire import D, collect, verify
from q56v_mutex import choose_one


def rank(weights, dest):
    torch.set_num_threads(1)
    model = verify(weights)
    generator = Generator(weights)
    src, groups, feedback, lock = collect(dest)
    if lock != load(D / "streams.json"):
        raise ValueError("changed observations, proposals or feedback")
    keys = {digest(t): t for t in src}
    cache = {}
    for p in dest.glob("feedback[0-9]*.json"):
        bank = ssm.Embeddings(p, False)
        cache.update(bank.get(load(p)))

    class Offline:
        def get(self, strings):
            return {s: cache[s] for s in strings}

    predictions = {}
    for k, g in sorted(groups.items()):
        text = keys[k]
        x = src[text]
        t, row = ssm_codec.unpack(ssm_codec.pack(text, x))
        if t != text or row.tobytes() != x.tobytes():
            raise ValueError("transport")
        vectors = np.stack([feedback[o["text"]] for o in g["options"]])
        one = choose_one(model, row, g, vectors)
        for arm, selector in (("cosine", None), ("q56", model)):
            output = ssm.decode(row, generator, Offline(), selector=selector)
            if (
                output["verified"]
                or output["selected"]["index"] != one[arm]
                or any(output[field] != g[field] for field in g)
            ):
                raise ValueError("CLI reproduction")
        predictions[k] = one
    save(dest / "choices.json", predictions)
    save(
        dest / "seal.json",
        {
            "choices": sha(dest / "choices.json"),
            "lists": sha(D / "lists.json"),
            "streams": sha(D / "streams.json"),
            "code": {
                n: sha(HERE / n)
                for n in ["ssm.py", "q56v_acquire.py", "q56v_mutex.py", "q56v_rank.py"]
            },
            "source_restored": len(keys),
            "cli_calls": 2 * len(keys),
        },
    )
    print("Sealed", len(predictions), "independent choices", sha(dest / "choices.json"))


if __name__ == "__main__":
    rank(*map(Path, sys.argv[1:]))
