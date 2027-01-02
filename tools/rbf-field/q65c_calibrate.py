"""Fit a clean-verb residual using only the two closed Q65c archives.

Replay with one BLAS thread and two extracted private kit roots followed by
the output directory. No captions, chosen indexes or final-panel rows enter.
"""

import json
from collections import Counter
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_data import SIZE
from q55_freeze import digest
from q61_sources import carrier
from q64b_panel import accepted
from q65_reader import ROOT, VERBS

PUBLIC = ROOT.parent / "q65c"
PENALTY = 0.1


def residual(z, target, specialist):
    """Unpenalized intercept, expressed in the original centered basis."""
    response = target - z @ specialist
    center, offset = z.mean(0), response.mean(0)
    x = z - center
    axes = np.linalg.solve(
        x.T @ x + PENALTY * np.eye(z.shape[1]), x.T @ (response - offset)
    )
    return axes, offset - center @ axes


def _batches(folder, tag, texts, manifest):
    # Reconstruct the exact q53_data.save byte stream absent from private kits.
    blocks = []
    for start in range(0, len(texts), SIZE):
        name = f"{tag}{start}"
        batch = texts[start : start + SIZE]
        serialized = json.dumps(batch, ensure_ascii=False, separators=(",", ":")) + "\n"
        path = folder / (name + ".f32")
        manifest[name] = [digest(serialized), sha(path)]
        if tag == "source":
            blocks.append(np.fromfile(path, dtype="<f4").reshape(len(batch), 1024))
    if blocks:
        return np.vstack(blocks)


def _example_block(folder, public, base, specialist):
    lock = load(public / "fingerprints.json")
    inv, design = load(public / "inventory.json"), load(public / "design.json")
    if lock["algorithm"] != "SHA-256" or any(
        sha(folder / name) != lock["inputs"][name]
        for name in ("panel.json", "lists.json", "cuts.json", "fit.json")
    ):
        raise ValueError("unrecognized Q65c archive")
    fit = load(folder / "fit.json")
    if (
        inv["panel"] != lock["inputs"]["panel.json"]
        or design["cuts"] != lock["inputs"]["cuts.json"]
        or fit["base"] != base
        or fit["model"] != specialist
        or lock["repository"]["papers/data/rbf-field/q65/q65.npz"] != base
        or lock["repository"]["papers/data/rbf-field/q65b/q65b.npz"] != specialist
        or load(folder / "lists.json")["source"] != lock["source_batches"]
    ):
        raise ValueError("Q65c checkpoint or inventory drift")
    rows = load(folder / "panel.json")
    cuts = load(folder / "cuts.json")
    texts = sorted((r["text"] for r in rows), key=digest)
    spans = set()
    for text in texts:
        c = cuts[digest(text)]
        bounds = c["old"] + [
            m["span"] for m in accepted(c["prior"]) + accepted(c["trace"])
        ]
        spans.update(carrier(text, *b) for b in bounds)
    extra = sorted(spans.difference(texts), key=digest)
    if (
        digest("\n".join(texts)) != inv["inputs"]
        or digest("\n".join(extra)) != design["span_inputs"]
    ):
        raise ValueError("Q65c source order drift")
    vectors = folder / "vectors" if (folder / "vectors").is_dir() else folder
    receipts = {}
    x = _batches(vectors, "source", texts, receipts)
    _batches(vectors, "span", extra, receipts)
    if digest(json.dumps(receipts, sort_keys=True)) != lock["source_batches"]:
        raise ValueError("Q65c private batches changed")
    positions = {t: i for i, t in enumerate(texts)}
    clean = [
        r for r in rows if r["type"] in ("request", "agenda") and r["view"] == "clean"
    ]
    if Counter(r["type"] for r in clean) != {"request": 256, "agenda": 256}:
        raise ValueError("expected 512 controlled clean reports")
    ids = [positions[r["text"]] for r in clean]
    labels = [VERBS.index(r["facts"][0]["verb"]) for r in clean]
    return (
        x[ids],
        labels,
        {
            "panel": inv["panel"],
            "lists": lock["inputs"]["lists.json"],
            "batches": lock["source_batches"],
            "rows": len(clean),
        },
    )


def train(first, second, out):
    base_file, specialist_file = (
        ROOT.parent / "q65/q65.npz",
        ROOT.parent / "q65b/q65b.npz",
    )
    base, specialist = sha(base_file), sha(specialist_file)
    blocks = [
        _example_block(Path(folder), public, base, specialist)
        for folder, public in ((first, PUBLIC), (second, PUBLIC / "confirmation"))
    ]
    with (
        np.load(base_file, allow_pickle=False) as b,
        np.load(specialist_file, allow_pickle=False) as s,
    ):
        z = unit(np.vstack([x for x, _, _ in blocks])) - b["center"]
        labels = np.concatenate([y for _, y, _ in blocks])
        axes, intercept = residual(z, np.eye(len(VERBS))[labels], s["axes"])
    if not np.isfinite(axes).all() or not np.isfinite(intercept).all():
        raise ValueError("invalid calibration")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    file = out / "verbs.npz"
    np.savez_compressed(file, axes=axes, intercept=intercept)
    info = {
        "base": base,
        "specialist": specialist,
        "model": sha(file),
        "penalty": PENALTY,
        "rows": len(labels),
        "verbs": list(VERBS),
        "training": [r for _, _, r in blocks],
        "trainer": sha(Path(__file__)),
    }
    save(out / "calibration.json", info)
    return info


if __name__ == "__main__":
    import sys

    print(train(*sys.argv[1:]))
