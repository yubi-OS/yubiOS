"""Training and observation assembly for the independent transfer test."""

from collections import defaultdict
from pathlib import Path

import numpy as np
import ssm_cross_language as language
import ssm_cross_route as geom
from q53_data import load, save, sha
from q55_data import embeddings
from ssm_cross_panel import ROOT, digest, keys, panel, read_fields, receipt, texts


def load_bank(raw):
    rows = list(panel())
    if load(ROOT / "panels.json") != rows:
        raise ValueError("changed panel")
    ordered = texts(rows)
    if digest("\n".join(ordered)) != load(ROOT / "design.json")["keys"]:
        raise ValueError("changed text order")
    return rows, embeddings(Path(raw), "cross", ordered)


def fixture():
    # All known registry entries and receipts must represent the stated fields.
    rows = list(panel())
    if rows != load(ROOT / "panels.json"):
        raise ValueError("journal regeneration")
    bank = texts(rows)
    if digest("\n".join(bank)) != load(ROOT / "design.json")["keys"]:
        raise ValueError("drift")
    for r in rows:
        for line, (_, q, sites) in zip(r["lines"], r["facts"], strict=True):
            for text in (line, receipt(r, line, 0), receipt(r, line, 1)):
                if read_fields(r, text) != (q, sorted(sites)):
                    raise ValueError("registry mismatch")
    return len(bank)


def groups(rows):
    blocks = defaultdict(list)
    for r in rows:
        blocks[r["block"]].append(r)
    return blocks.values()


def observations(bank, block, returns):
    """One report per query. Only keys determine cuts, curve and all transforms."""
    index = keys(block[0])
    if any(keys(r) != index for r in block):
        raise ValueError("mixed banks")
    lines = [t for r in block for t in r["lines"]]
    queries = lines.copy()
    if returns:
        queries.extend(
            receipt(r, t, y) for r in block for t in r["lines"] for y in (0, 1)
        )
    ref = np.stack([bank[t] for t in index])
    q = np.stack([bank[t] for t in queries])
    k, ablated, meta = geom.route(ref, q)
    return k, ablated, meta, queries, index


def fit(rows, bank):
    if {r["split"] for r in rows} != {"train"}:
        raise ValueError("training only")
    sources = language.train(rows)
    raw = []
    for b in groups(rows):
        raw.append(observations(bank, b, False)[0])
    a = np.vstack(raw)
    target = np.array([f[0] for b in groups(rows) for r in b for f in r["facts"]])
    return {
        "source": sources,
        "field": geom.train(a[:, -1], target),
        "native": geom.train(a[:, 0], target),
    }


def freeze(raw, folder):
    rows, (bank, manifest) = load_bank(raw)
    train = [r for r in rows if r["split"] == "train"]
    value = fit(train, bank)
    save(folder / "fit.json", value)
    save(
        folder / "capture.json",
        {"batches": manifest, "hash": sha(folder / "fit.json"), "rows": len(bank)},
    )
