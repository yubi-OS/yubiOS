"""Q44 input construction, frozen vector receipts and licensed text surfaces."""

import csv, random, sys
from itertools import combinations
from pathlib import Path
import numpy as np
import relations as r
from relations import data
from grounded import action
import formation_data as prior

ROOT = data.DATA.parent / "transport"
NAMES = ["Bryn", "Cleo", "Ilan", "Nora"]
PANELS = ["new", "prior"]


def records():
    pairs = list(combinations(NAMES, 2))
    forms = list(
        csv.reader((ROOT / "forms.tsv").read_text().splitlines(), delimiter="\t")
    )
    assert tuple(row[0] for row in forms) == r.VERBS
    rows = []
    for i, (v, *patterns) in enumerate(forms):
        assert len(patterns) == 4
        for j, t in enumerate(patterns):
            pair = pairs[(5 * i + j // 2) % 6]
            for a, b in [pair, pair[::-1]]:
                rows.append((data.fill(t, a, b), a, v, b, j))
    random.Random(4401).shuffle(rows)
    return rows


def hypotheses(names):
    return [
        (x, v, y)
        for a, b in combinations(sorted(names), 2)
        for v in r.VERBS
        for x, y in [(a, b), (b, a)]
    ]


def surfaces(t):
    a, v, b = t
    active, passive = action(a, v, b)
    return [active, passive, f"It is {a} who {v} {b}.", active + " " + passive]


def prompts():
    queries = [q for q, *_ in records()]
    marked = sorted({s for q in queries for s in r.probes(q, r.bind(q, NAMES))})
    prev = set(
        data.marker_texts()
        + data.read(data.DATA / "transfer-receipt.json")["texts"]
        + data.read(prior.ROOT / "fresh-receipt.json")["texts"]
    )
    assert not prev.intersection(marked), prev.intersection(marked)
    assert len(queries) == len(marked) == 96
    seq = queries + marked + data.anchors(NAMES)
    assert len(set(seq)) == len(seq) == 336
    return seq


def render_bank(names):
    return [q for t in hypotheses(names) for q in surfaces(t)[1:]]


def prepare(dest):
    dest.mkdir(exist_ok=True, parents=True)
    for k, texts in [
        ("new", prompts()),
        ("styles", render_bank(NAMES)),
        ("priorstyles", render_bank(prior.NAMES)),
    ]:
        print(k, len(texts))
        data.save(dest / (k + ".json"), texts)


def archive(name, dest):
    seq = data.read(dest / (name + ".json"))
    raw = (dest / (name + ".f32")).read_bytes()
    assert len(seq) == len(set(seq)) and len(raw) == len(seq) * 4096
    M = np.frombuffer(raw, "<f4").reshape(-1, 1024)
    assert np.isfinite(M).all() and np.all(np.linalg.norm(M, axis=1) > 0)
    path = ROOT / (name + ".f32")
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("changed bank")
    path.write_bytes(raw)
    data.save(
        ROOT / (name + "-receipt.json"),
        dict(
            model="@cf/baai/bge-m3",
            pooling="cls",
            shape=list(M.shape),
            sha256=data.digest(raw),
            texts=seq,
        ),
    )


def load(name, seq=None):
    rec = data.read(ROOT / (name + "-receipt.json"))
    if rec.get("pooling") != "cls":
        raise ValueError("pooling")
    texts = rec["texts"] if seq is None else seq
    return dict(zip(texts, r.read_bank(ROOT, name, texts), strict=True))


def inputs(panel):
    if panel == "prior":
        q, x, bank, A = prior.load()
        return q, x, bank, A, prior.NAMES
    if panel != "new":
        raise ValueError("unknown panel")
    table = load("new")
    q = list(table)[:96]
    assert list(table)[192:] == data.anchors(NAMES)
    assert (
        sorted({s for z in q for s in r.probes(z, r.bind(z, NAMES))})
        == list(table)[96:192]
    )
    return (
        q,
        np.stack([table[t] for t in q]),
        {k: table[k] for k in list(table)[96:192]},
        np.stack(list(table.values())[192:]),
        NAMES,
    )


if __name__ == "__main__":
    cmd, d = sys.argv[1], Path(sys.argv[2])
    if cmd == "prepare":
        prepare(d)
    elif cmd == "archive":
        for name in sys.argv[3:]:
            archive(name, d)
    else:
        raise ValueError(cmd)
