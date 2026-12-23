"""Construct Q41 input banks and blinded requests. Keep outcome joins in scoring."""

from pathlib import Path
from itertools import combinations
import json
import csv
import random
import sys
import hashlib
import re

DATA = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/relations"
HIST = DATA.parent / "grounded"
MARKERS = ("Robin", "Taylor")
SPLITS = ("train", "dev", "test", "q40")
PAIRS = {
    "train": [("Maya", "Leo"), ("Priya", "Jon")],
    "dev": [("Emil", "Iris"), ("Owen", "Zara")],
    "test": [
        ("Asha", "Felix"),
        ("Felix", "Kiara"),
        ("Kiara", "Hugo"),
        ("Hugo", "Mei"),
        ("Mei", "Ravi"),
        ("Ravi", "Asha"),
    ],
    "q40": [("Alex", "Jordan")],
}


def read(file):
    return json.loads(file.read_text())


def save(file, obj):
    file.write_text(
        json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        + "\n"
    )


with (DATA / "patterns.tsv").open() as f:
    PATTERNS = {verb: row for verb, *row in list(csv.reader(f, delimiter="\t"))[1:]}
VERBS = tuple(PATTERNS)


def roster(split):
    return sorted({w for pair in PAIRS[split] for w in pair})


def fill(template, a, b):
    return re.sub(r"\b[XY]\b", lambda m: a if m[0] == "X" else b, template)


def rows(split):
    records = []
    if split == "q40":
        prompts = read(HIST / "challenge-receipt.json")["texts"][25:49]
        for i, q in enumerate(prompts):
            a, b = PAIRS["q40"][0][:: 1 if i % 2 == 0 else -1]
            records.append((q, a, VERBS[i // 2], b))
    else:
        section = {"train": slice(6), "dev": slice(6, 8), "test": slice(8, 10)}[split]
        for v, variants in PATTERNS.items():
            for s in variants[section]:
                for a, b in PAIRS[split]:
                    for x, y in [(a, b), (b, a)]:
                        records.append((fill(s, x, y), x, v, y))
        random.Random(34241).shuffle(records)
    return records


def anchors(names):
    return [
        f"{x} {v} {y}."
        for a, b in combinations(sorted(names), 2)
        for v in VERBS
        for x, y in [(a, b), (b, a)]
    ]


def bank_texts(split):
    return [r[0] for r in rows(split)] + anchors(roster(split))


def marker_texts():
    templates = [s for row in PATTERNS.values() for s in row]
    for q, *_ in rows("q40")[::2]:
        templates.append(q.replace("Alex", "X").replace("Jordan", "Y"))
    return sorted(
        {fill(t, a, b) for t in templates for a, b in (MARKERS, MARKERS[::-1])}
    )


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def strings(key):
    return marker_texts() if key == "markers" else bank_texts(key)


def archive(key, work):
    texts = strings(key)
    assert texts == read(work / (key + ".json"))
    raw = (work / (key + ".f32")).read_bytes()
    assert len(raw) == len(texts) * 4096
    if key == "q40":
        raise ValueError("reuse archived Q40 bank")
    if key == "test":
        cut = 4096 * (len(texts) - len(anchors(roster(key))))
        for i, piece in enumerate((raw[:cut], raw[cut:])):
            (DATA / f"test-{i}.f32").write_bytes(piece)
    else:
        (DATA / (key + ".f32")).write_bytes(raw)
    save(
        DATA / (key + "-receipt.json"),
        dict(
            model="@cf/baai/bge-m3",
            shape=[len(texts), 1024],
            sha256=digest(raw),
            texts=texts,
        ),
    )


if __name__ == "__main__":
    work = Path(sys.argv[2])
    work.mkdir(parents=True, exist_ok=True)
    for key in ("train", "dev", "test", "markers"):
        if sys.argv[1] == "prepare":
            seq = strings(key)
            assert len(seq) == len(set(seq))
            save(work / (key + ".json"), seq)
            print(key, len(seq))
        elif sys.argv[1] == "archive":
            archive(key, work)
        else:
            raise SystemExit("choose prepare or archive")
    assert bank_texts("q40") == read(HIST / "challenge-receipt.json")["texts"][25:]
