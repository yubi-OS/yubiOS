"""Q55 ranked prompts and exact inventory checks for CLS vectors."""

import sys
from pathlib import Path

import numpy as np
from q53_adapt import spans
from q53_data import HERE, load, save, sha
from q53_data import D as Q53
from q54_data import triplet
from q55_frames import FIELDS, PEOPLE, VALUES, challenge, reference, render

D = Q53.parent / "q55"
SIZE = 192


def batches(root, tag, texts):
    if len(set(texts)) != len(texts):
        raise ValueError("duplicate string")
    for i in range(0, len(texts), SIZE):
        name = f"{tag}{i}"
        save(root / (name + ".json"), texts[i : i + SIZE])
        print(name)


def embeddings(root, tag, texts):
    x = []
    manifest = {}
    for i in range(0, len(texts), SIZE):
        f = root / f"{tag}{i}.json"
        if load(f) != texts[i : i + SIZE]:
            raise ValueError("wrong text order")
        v = f.with_suffix(".f32")
        x.append(np.fromfile(v, "<f4").reshape(len(texts[i : i + SIZE]), 1024))
        manifest[f.stem] = [sha(f), sha(v)]
    a = np.vstack(x)
    if not np.isfinite(a).all() or np.any(np.linalg.norm(a, axis=1) < 1e-8):
        raise ValueError("invalid row")
    return dict(zip(texts, a, strict=True)), manifest


def panels():
    composed = challenge()
    phrases = load(HERE / "q55_phrases.json")
    prose = load(HERE / "q55_open.json")
    assert len(composed) == 256 and len(phrases) == 64 and len(prose) == 32
    for r in composed + phrases:
        assert all(r[k] in values for k, values in zip(FIELDS, VALUES[:6], strict=True))
        assert (r["actor"] in PEOPLE[:8]) != (r["recipient"] in PEOPLE[:8])
    assert len({r["id"] for r in composed + phrases + prose}) == 352
    return composed, phrases, prose


def inventory(root):
    a, b, c = panels()
    primary = [r["text"] for r in a + b] + [
        r[k] for r in c for k in ("claim", "support", "conflict", "missing")
    ]
    assert len({t.strip().casefold() for t in primary}) == len(primary) == 448
    used = {t.casefold() for t in load(root / "language.json")} | {
        render(r).casefold() for r in reference()
    }
    if any(t.casefold() in used for t in primary):
        raise ValueError("training overlap")
    windows = {s for r in c for p, _ in triplet(r) for s in spans(p)}
    return sorted(set(primary) | windows)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    tag = sys.argv[2]
    if tag == "ref":
        batches(root, tag, [render(r) for r in reference()])
    elif tag == "eval":
        batches(root, tag, inventory(root))
    else:
        raise ValueError("expected ref or eval")
