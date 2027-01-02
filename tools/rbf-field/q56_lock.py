"""Pin the existing Q55b lists and their vector streams before changing selection."""

import sys
from pathlib import Path

import numpy as np
from q53_data import HERE, load, save, sha
from q55_data import D as PREVIOUS
from q55_data import embeddings
from q55_freeze import digest
from q55b_regression import state
from q55b_run import inputs

D = PREVIOUS.parent / "q56"


def history(old, prior, root):
    seal = load(PREVIOUS / "replication-seal.json")
    for name, expected in seal["files"].items():
        if sha(root / name) != expected:
            raise ValueError(name)
    if sha(HERE / "q55b_blind.json") != seal["blind"]:
        raise ValueError("changed development panel")
    texts, bank, items = inputs(old, prior, root)
    if items != seal["fresh"]:
        raise ValueError("source vectors")
    src, records, prose, captions, _, cache = state(old, prior, root)
    src.update(bank)
    extra, files = embeddings(root, "check", load(root / "again-needed.json"))
    if files != load(PREVIOUS / "regression.json")["extra"]:
        raise ValueError("prose vectors")
    cache.update(extra)
    groups = {
        digest(t): g["revision"]
        for t, g in zip(texts, load(root / "revision-proposals.json"), strict=True)
    }
    groups.update(load(root / "again-choices.json"))
    if len(groups) != 592 or set(groups) != {
        digest(s) for s in texts + prose + captions
    }:
        raise ValueError("expected complete Q55b proposals")
    return texts, prose, captions, records, src, cache, groups


def snapshot(src, cache, groups):
    import hashlib
    import json

    sources = {digest(s): v for s, v in src.items()}
    stream = hashlib.sha256()
    entries = {}
    for key, q in sorted(groups.items()):
        data = json.dumps(
            q, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
        stream.update(data)
        for v in [sources[key], *[cache[o["text"]] for o in q["options"]]]:
            x = np.asarray(v, dtype="<f4")
            if (
                x.shape != (1024,)
                or not np.isfinite(x).all()
                or np.linalg.norm(x) < 1e-8
            ):
                raise ValueError("invalid vector")
            stream.update(x.tobytes())
        entries[key] = hashlib.sha256(data).hexdigest()
    return {
        "rows": len(groups),
        "options": sum(len(q["options"]) for q in groups.values()),
        "ordered_lists": entries,
        "with_vectors": stream.hexdigest(),
    }


def check(root, src, cache, groups, path):
    result = snapshot(src, cache, groups)
    result["files"] = {
        n: sha(root / n)
        for n in (
            "revision-proposals.json",
            "again-choices.json",
            "event.npz",
            "roles.npz",
            "language.npz",
            "decoder.npz",
        )
    }
    result["code"] = {
        n: sha(HERE / n)
        for n in (
            "q55b_generate.py",
            "q55_generate.py",
            "q54_feedback.py",
            "q54_decoder.py",
        )
    }
    if path and result != load(path):
        raise ValueError("changed Q55b lists, vectors, generator or baseline")
    return result


if __name__ == "__main__":
    old, prior, root, dest = map(Path, sys.argv[1:])
    *_, src, cache, groups = history(old, prior, root)
    if dest.exists():
        raise FileExistsError(dest)
    lock = check(root, src, cache, groups, None)
    save(dest, lock)
    print(lock["rows"], lock["options"], lock["with_vectors"])
