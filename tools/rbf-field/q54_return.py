"""Compare generated captions, replayed inputs and a permutation, including domain shift."""

import sys
from pathlib import Path

import numpy as np
from q53_adapt import spans
from q53_data import load, save, sha, vectors
from q53_model import unit
from q54_data import TEST, panel, read, triplet
from q54_decoder import decode, tokens
from q54_freeze import key, models
from q54_model import classify


def prepare(root):
    source = load(root / "decoder-rows.json")
    for tag, field in [("rot", "permuted"), ("again", "source"), ("free", "decoded")]:
        save(root / (tag + ".json"), [r[field] for r in source[:128]])
    bank = {k: v for name in TEST for k, v in read(root, name).items()}
    texts = sorted(
        {s for name in TEST for r in panel(name) for pair in triplet(r) for s in pair}
    )
    assert len(texts) == 432
    output = decode(root / "decoder.npz", np.stack([bank[t] for t in texts]))
    if any(not t.strip() for t in output):
        raise ValueError("empty caption")
    save(root / "caption-map.json", dict(zip(texts, output, strict=True)))
    strings = sorted({u for s in output for u in [s, *spans(s)]})
    for j in range(0, len(strings), 128):
        save(root / f"caption{j}.json", strings[j : j + 128])
    print(
        len(strings),
        len(set(output)),
        sum(x == y for x, y in zip(texts, output, strict=True)),
    )


def run(old, root):
    inputs = {}

    def batch(tag):
        s = root / (tag + ".json")
        f = s.with_suffix(".f32")
        inputs[tag] = [sha(s), sha(f)]
        strings = load(s)
        x = np.fromfile(f, "<f4").reshape(len(strings), 1024)
        unit(x)
        return strings, x

    sources, repeated = batch("again")
    generated, free = batch("free")
    _, permuted = batch("rot")
    bank = vectors(old, "s")
    orig = np.stack([bank[t] for t in sources])

    def cos(x, y):
        return np.sum(unit(x) * unit(y), 1)

    c = cos(orig, free)
    rows = load(root / "decoder-rows.json")

    def neg(s):
        return bool(
            set(tokens(s))
            & {"no", "not", "never", "nobody", "nothing", "none", "neither"}
        )

    cues = np.array(
        [[neg(r[k]) for k in ("source", "decoded", "permuted")] for r in rows]
    )

    def cue_stats(i):
        return (
            np.bincount(2 * cues[:, 0] + cues[:, i], minlength=4).reshape(2, 2).tolist()
        )

    a = {
        "n": len(c),
        "generated": float(c.mean()),
        "rotated": float(cos(orig, permuted).mean()),
        "repeat": float(cos(orig, repeated).mean()),
        "repeat_exact": int((orig.view("u4") == repeated.view("u4")).all(1).sum()),
        "n_exact": sum(s == t for s, t in zip(sources, generated, strict=True)),
        "high_cosine_inexact": int(
            sum(
                v >= 0.9 and s != t
                for v, s, t in zip(c, sources, generated, strict=True)
            )
        ),
        "negative_cue_all": cue_stats(1),
        "rotated_cue_all": cue_stats(2),
    }
    compiled = load(root / "caption-map.json")
    vectors_out = {}
    strings = sorted({u for s in compiled.values() for u in [s, *spans(s)]})
    for j in range(0, len(strings), 128):
        t, v = batch(f"caption{j}")
        assert t == strings[j : j + 128]
        vectors_out.update(zip(t, v, strict=True))
    vectors_in = {s: v for name in TEST for s, v in read(root, name).items()}
    before = np.stack([vectors_in[t] for t in compiled])
    after = np.stack([vectors_out[t] for t in compiled.values()])
    assert list(compiled.values()) == decode(root / "decoder.npz", before)
    hybrid, fits = models(old, root)
    cm = np.zeros((3, 3), int)
    calls = load(root / "calls.json")
    flips = 0
    from q53_model import LABELS

    for name in TEST:
        for row in panel(name):
            for i, (p, h) in enumerate(triplet(row)):
                j = LABELS.index(
                    classify(
                        compiled[p], compiled[h], vectors_out, hybrid, fits["contrast"]
                    )["prediction"]
                )
                cm[i, j] += 1
                flips += int(j != np.argmax(calls[key(p, h)]["contrast"]))
    b = {
        "n": len(compiled),
        "exact": sum(s == t for s, t in compiled.items()),
        "distinct": len(set(compiled.values())),
        "cosine": float(cos(before, after).mean()),
        "confusion": cm.tolist(),
        "flips": flips,
    }
    out = {"captions": a, "authored": b, "batches": inputs}
    save(root / "return.json", out)
    print(a, b)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        prepare(Path(sys.argv[1]))
    else:
        run(*map(Path, sys.argv[1:]))
