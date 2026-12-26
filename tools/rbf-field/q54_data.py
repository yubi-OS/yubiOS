"""Q54. Fixed-claim contrast panels and ordered, full-coordinate acquisition."""

import sys
from pathlib import Path

import numpy as np
from q53_adapt import spans
from q53_data import HERE, KEYS, load, save
from q53_data import D as Q53
from q53_follow import split

D = Q53.parent / "q54"
TEST = ("natural", "counter")
REL = ("support", "conflict", "missing")


def panel(name):
    rows = load(HERE / f"q54_{name}.json")
    n = 72 if name == "train" else 54
    assert len(rows) == n and len({r["skill"] for r in rows}) == 6
    for i, r in enumerate(rows, 1):
        assert r["id"] == f"{name[0]}{i:02d}"
        assert set(r) == {"id", "skill", "claim", *REL}
        assert all(isinstance(x, str) and x.strip() == x and x for x in r.values())
    return rows


def triplet(r):
    if "passage" in r:
        return [(r["passage"], r[k]) for k in KEYS]
    return [(r[k], r["claim"]) for k in REL]


def inventory(root, names):
    for name in names:
        texts = sorted(
            {s for r in panel(name) for p, h in triplet(r) for s in [p, h, *spans(p)]}
        )
        for j in range(0, len(texts), 150):
            tag = f"{name}{j}"
            save(root / (tag + ".json"), texts[j : j + 150])
            print(tag, len(texts[j : j + 150]))


def audit():
    historical = [r for group in split() for r in group]
    panels = {"history": historical, **{k: panel(k) for k in ("train", *TEST)}}
    seen = set()
    for k, rs in panels.items():
        texts = [
            s.casefold() for r in rs for s in {s for pair in triplet(r) for s in pair}
        ]
        if len(set(texts)) != 4 * len(rs) or seen.intersection(texts):
            raise ValueError("duplicate text in " + k)
        seen.update(texts)
    return panels


def read(root, name):
    bank = {}
    expected = sorted(
        {s for r in panel(name) for p, h in triplet(r) for s in [p, h, *spans(p)]}
    )
    for j in range(0, len(expected), 150):
        base = root / f"{name}{j}"
        texts = load(base.with_suffix(".json"))
        if texts != expected[j : j + 150]:
            raise ValueError("batch order mismatch")
        x = np.fromfile(base.with_suffix(".f32"), dtype="<f4").reshape(len(texts), 1024)
        if not np.isfinite(x).all() or np.any(np.linalg.norm(x, axis=1) < 1e-9):
            raise ValueError("invalid vector")
        bank.update(zip(texts, x, strict=True))
    return bank


if __name__ == "__main__":
    inventory(Path(sys.argv[1]), sys.argv[2:] or ["train", *TEST])
