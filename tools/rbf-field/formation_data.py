"""Q43 synthetic challenge. Source texts, marker pairs, then every possible output."""

from pathlib import Path
import csv, random, sys
from itertools import combinations
import numpy as np
import relations as r
from relations import data

ROOT = data.DATA.parent / "formation"
NAMES = ["Dara", "Lina", "Nico", "Otis"]
PAIRS = list(combinations(NAMES, 2))


def records():
    forms = list(
        csv.reader((ROOT / "forms.tsv").read_text().splitlines(), delimiter="\t")
    )
    assert [v[0] for v in forms] == list(r.VERBS)
    result = []
    for i, (verb, *texts) in enumerate(forms):
        for j, t in enumerate(texts):
            pair = PAIRS[(i + j // 2) % len(PAIRS)]
            for a, b in (pair, pair[::-1]):
                result.append((data.fill(t, a, b), a, verb, b, j))
    random.Random(43001).shuffle(result)
    return result


def texts():
    queries = [v[0] for v in records()]
    markers = sorted({s for q in queries for s in r.probes(q, r.bind(q, NAMES))})
    assert len(set(queries)) == len(markers) == 96
    assert not set(markers) & set(
        data.marker_texts() + data.read(data.DATA / "transfer-receipt.json")["texts"]
    )
    seq = queries + markers + data.anchors(NAMES)
    assert len(set(seq)) == len(seq) == 336
    return seq


def load():
    receipt = ROOT / "fresh-receipt.json"
    if (
        data.digest(receipt.read_bytes())
        != "b27a44c1bb48e30fb1986533359a5e95d63e08d8cadf59ca82725fad55dd7e88"
    ):
        raise ValueError("unexpected Q43 input order or receipt")
    seq = data.read(receipt)["texts"]
    x = r.read_bank(ROOT, "fresh", seq)
    return seq[:96], x[:96], dict(zip(seq[96:192], x[96:192], strict=True)), x[192:]


if __name__ == "__main__":
    if sys.argv[1] == "request":
        data.save(Path(sys.argv[2]), texts())
    elif sys.argv[1] == "archive":
        raw = Path(sys.argv[2]).read_bytes()
        if data.digest(raw) != data.read(ROOT / "fresh-receipt.json")["sha256"]:
            raise ValueError("fresh bytes differ from the frozen bank")
        assert len(raw) == len(texts()) * 4096
        (ROOT / "fresh.f32").write_bytes(raw)
        data.save(
            ROOT / "fresh-receipt.json",
            dict(
                texts=texts(),
                sha256=data.digest(raw),
                model="@cf/baai/bge-m3",
                pooling="cls",
                shape=[len(texts()), 1024],
            ),
        )
        _, x, _, a = load()
        print("archived", x.shape, a.shape, data.digest(raw))
