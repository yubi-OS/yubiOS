"""Q66 vector comparison. Only the development fit and final scorer read labels.

Each inference call sees one query vector, ordered generated offers and their
feedback vectors. The caller obtains missing BGE-M3 CLS vectors separately.
"""

import argparse
from pathlib import Path

import numpy as np
import ssm_codec
import torch
from q53_data import load, save, sha
from q55_data import SIZE
from q55_freeze import digest
from q55b_generate import Generator
from q63_predicate import AllVerbs
from q64_run import menu
from q65_run import Q65E, frozen
from q65c_calibrate import _batches


def matrix(path, n):
    if not n and not path.exists():
        return np.empty((0, 1024), dtype="<f4")
    if path.stat().st_size != n * 4096:
        raise ValueError(f"wrong row count for {path.name}")
    a = np.fromfile(path, dtype="<f4").reshape(n, 1024)
    if not np.isfinite(a).all() or np.any(np.max(np.abs(a), axis=1) == 0):
        raise ValueError("invalid BGE-M3 coordinates")
    return a


def archive(primary):
    """Reuse the sealed caption stream only. Never retrieve a candidate from it."""
    receipt = frozen(primary, "choices", trial=Q65E)
    if sha(primary / "lists.json") != receipt["lists"]:
        raise ValueError("Q65e manifest mismatch")
    if sha(primary / "captions.json") != load(primary / "lists.json")["captions"]:
        raise ValueError("Q65e caption IDs changed")
    texts = load(primary / "captions.json")
    lengths = {}
    path = primary / "vectors"
    _batches(path, "keys", texts, lengths)
    if lengths != receipt["keys"]:
        raise ValueError("Q65e caption embedding mismatch")
    bank = {}
    for start in range(0, len(texts), SIZE):
        batch = texts[start : start + SIZE]
        vectors = matrix(path / f"keys{start}.f32", len(batch))
        bank.update(zip(batch, vectors, strict=True))
    return bank


def proposals(work, weights):
    texts = load(work / "sources.json")
    if (
        not isinstance(texts, list)
        or not texts
        or not all(isinstance(t, str) and t.strip() for t in texts)
    ):
        raise ValueError("expected a nonempty array of source text")
    vectors = matrix(work / "sources.f32", len(texts))
    base = Generator(weights)
    gen = AllVerbs(base)
    menus = []
    for text, x in zip(texts, vectors, strict=True):
        source, y = ssm_codec.unpack(ssm_codec.pack(text, x))
        if source != text or y.tobytes() != x.tobytes():
            raise ValueError("codec mismatch")
        offers = menu(gen, y)
        if offers and (len(offers) != 29 or offers[:9] != menu(base, y)):
            raise ValueError("matched Q56 menu prefix lost")
        menus.append(offers)
    return vectors, menus, gen


def required(menus, bank):
    return sorted({t for m in menus for t in m} - bank.keys(), key=digest)


def prepare(work, weights, primary):
    _, menus, _ = proposals(work, weights)
    need = required(menus, archive(primary))
    save(work / "menu.json", menus)
    save(work / "needed.json", need)
    return {"queries": len(menus), "routed": sum(map(bool, menus)), "new": len(need)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name, args in {
        "menu": "work weights primary",
        "fit": "primary weights model",
        "predict": "work weights primary model",
        "deliver": "work weights primary model",
        "score": "work",
    }.items():
        p = commands.add_parser(name)
        for arg in args.split():
            p.add_argument(arg, type=Path)
    p = commands.add_parser("decode")
    for arg in ("vector", "weights", "model", "cache"):
        p.add_argument(arg, type=Path)
    p.add_argument("--policy", choices=("switch", "predicate"), default="switch")
    args = vars(parser.parse_args())
    act = args.pop("action")
    torch.set_num_threads(1)
    if act == "menu":
        print(prepare(**args))
    elif act == "decode":
        import json

        from q66_switch_run import decode

        print(json.dumps(decode(**args), allow_nan=False))
    else:
        from q66_switch_run import deliver, fit, predict, score

        print(
            {"fit": fit, "predict": predict, "deliver": deliver, "score": score}[act](
                **args
            )
        )


if __name__ == "__main__":
    main()
