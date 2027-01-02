"""Separate Q41 transfer challenge. Keep fitting and primary endpoints unchanged."""

import csv
import importlib
from pathlib import Path
import random
import sys

import relations as r
from relations import data

run = importlib.import_module("relation-run")
DATA = data.DATA
PAIRS = [("Eva", "Evan"), ("Simon", "Simone"), ("Anna", "Anne")]
NAMES = sorted(n for p in PAIRS for n in p)


def rows():
    with (DATA / "transfer.tsv").open() as f:
        table = list(csv.reader(f, delimiter="\t"))[1:]
    assert [line[0] for line in table] == list(r.VERBS)
    cases = []
    for j, (v, *forms) in enumerate(table):
        for k, t in enumerate(forms):
            p = PAIRS[(j + k) % len(PAIRS)]
            for a, b in (p, p[::-1]):
                cases.append((data.fill(t, a, b), a, v, b))
    random.Random(34242).shuffle(cases)
    return cases


def texts():
    queries = [q for q, *_ in rows()]
    marked = sorted({s for q in queries for s in r.probes(q, r.bind(q, NAMES))})
    assert len(marked) == len(queries) == 96
    assert not set(marked) & set(data.marker_texts())
    return dict(transfer=queries + marked, roster=data.anchors(NAMES))


def archive(root):
    for name, seq in texts().items():
        assert seq == data.read(root / (name + ".json"))
        raw = (root / (name + ".f32")).read_bytes()
        assert len(raw) == len(seq) * 4096
        (DATA / (name + ".f32")).write_bytes(raw)
        data.save(
            DATA / (name + "-receipt.json"),
            dict(
                model="@cf/baai/bge-m3",
                shape=[len(seq), 1024],
                texts=seq,
                sha256=data.digest(raw),
            ),
        )


def inputs():
    prompts = data.read(DATA / "transfer-receipt.json")["texts"]
    bank = r.read_bank(DATA, "transfer", prompts)
    return (
        prompts[:96],
        bank[:96],
        r.read_bank(DATA, "roster", data.anchors(NAMES)),
        dict(zip(prompts[96:], bank[96:], strict=True)),
    )


def predict():
    model = r.Reader()
    prompts, x, anchors, model.bank = inputs()
    return [
        run.one(model, q, v, NAMES, anchors) for q, v in zip(prompts, x, strict=True)
    ]


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "prepare":
        for name, seq in texts().items():
            data.save(Path(sys.argv[2]) / (name + ".json"), seq)
            print(name, len(seq))
    elif mode == "freeze":
        archive(Path(sys.argv[2]))
        data.save(DATA / "transfer-predictions.json", predict())
    else:
        raise SystemExit("use prepare or freeze")
