"""Independent Q55b replication. Corrected control and expanded proposals, frozen selector."""

import sys
from pathlib import Path

import numpy as np
import torch
from q53_data import HERE, load, save, sha
from q54_decoder import unit
from q55_data import D, batches, embeddings
from q55_fit import ridge
from q55_frames import PEOPLE, VALUES, reference, render
from q55_freeze import all_candidates, digest, sources
from q55_generate import NAMES, select
from q55_generate import Generator as Initial
from q55_variants import examples
from q55b_generate import Generator, parse
from q55b_reference import blind, corrected, pending_ref, pending_test, proper, training


def fit(root):
    refs = training()
    old = load(root / "fit.json")["batches"]
    vec = {}
    for tag, texts in [
        ("ref", [render(r) for r in reference()]),
        ("aug", list(examples())),
    ]:
        y, manifest = embeddings(root, tag, texts)
        assert all(old[k] == v for k, v in manifest.items())
        vec.update(y)
    y, wide = embeddings(root, "wide", pending_ref())
    vec.update(y)
    x = unit(np.stack([vec[s] for s in refs]))
    labels = np.array(
        [
            [f[k] == v for k, opts in zip(NAMES, VALUES, strict=True) for v in opts]
            for f in refs.values()
        ],
        float,
    )
    model = ridge(x, labels, 0.08)
    axes = []
    centers = []
    bias = []
    for person in PEOPLE:
        target = np.array(
            [
                int(f["actor"] == person) - int(f["recipient"] == person)
                for f in refs.values()
            ]
        )
        sub = x[target != 0]
        sign = target[target != 0].astype(float)
        center = sub.mean(0)
        z = sub - center
        w = z.T @ np.linalg.solve(z @ z.T + 0.18 * np.eye(len(z)), sign - sign.mean())
        axes.append(w)
        centers.append(center)
        bias.append(sign.mean())
    np.savez(root / "roles.npz", centers=centers, axes=axes, bias=bias, **model)
    save(
        root / "replication-fit.json",
        {
            "n": len(refs),
            "wide": wide,
            "roles": sha(root / "roles.npz"),
            "code": {
                n: sha(HERE / n)
                for n in ["q55b_generate.py", "q55b_reference.py", "q54_feedback.py"]
            },
        },
    )


def inputs(old, prior, root):
    _base, bank, _ = sources(old, prior, root)
    fresh, items = embeddings(root, "fresh", pending_test())
    bank.update(fresh)
    panel = corrected() + blind()
    texts = sorted([r["text"] for r in panel], key=digest)
    assert len(texts) == len(set(texts)) == 336
    assert not {s.casefold() for s in texts} & {
        s.casefold() for s in [*training(), *load(root / "language.json")]
    }
    return texts, bank, items


def old_cache(root):
    groups = load(root / "proposals.json")
    cache, manifest = embeddings(root, "pick", all_candidates(groups))
    if load(D / "seal.json")["pick"] != manifest:
        raise ValueError("candidate cache")
    return cache


def prepare(old, prior, root):
    torch.set_num_threads(1)
    texts, bank, _ = inputs(old, prior, root)
    models = [Initial(root), Generator(root)]
    groups = []
    for s in texts:
        a, b = [model.propose(bank[s]) for model in models]
        for option in a["options"]:
            option["text"] = proper(option["text"])
        for g in (a, b):
            assert len(g["options"]) <= 9
            if g["route"] == "event":
                assert all(parse(o["text"]) == o["frame"] for o in g["options"])
        groups.append({"initial": a, "revision": b})
    save(root / "revision-proposals.json", groups)
    new = sorted(set(all_candidates(groups)) - set(old_cache(root)))
    batches(root, "verify", new)
    print(len(new), sha(root / "revision-proposals.json"))


def freeze(old, prior, root):
    texts, bank, items = inputs(old, prior, root)
    fitinfo = load(root / "replication-fit.json")
    assert sha(root / "roles.npz") == fitinfo["roles"]
    for k, h in fitinfo["code"].items():
        assert sha(HERE / k) == h
    groups = load(root / "revision-proposals.json")
    cache = old_cache(root)
    new = sorted(set(all_candidates(groups)) - set(cache))
    extra, manifest = embeddings(root, "verify", new)
    cache.update(extra)
    choices = {}
    for s, g in zip(texts, groups, strict=True):
        choices[digest(s)] = {
            k: select(bank[s], q, [cache[o["text"]] for o in q["options"]])
            for k, q in g.items()
        }
    save(root / "revision-returns.json", choices)
    save(
        root / "replication-seal.json",
        {
            "fresh": items,
            "verify": manifest,
            "blind": sha(HERE / "q55b_blind.json"),
            "files": {
                f: sha(root / f)
                for f in [
                    "revision-proposals.json",
                    "revision-returns.json",
                    "replication-fit.json",
                ]
            },
        },
    )


if __name__ == "__main__":
    old, prior, root = map(Path, sys.argv[2:])
    if sys.argv[1] == "prepare":
        fit(root)
        prepare(old, prior, root)
    elif sys.argv[1] == "freeze":
        freeze(old, prior, root)
    else:
        raise ValueError("prepare or freeze")
