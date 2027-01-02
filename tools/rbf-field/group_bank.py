"""Fixed role and voice factorials. Call review_bank.py separately to request CLS embeddings."""

from pathlib import Path
import sys, json
import numpy as np

OLD = [
    ("Ari", "started", "Bea"),
    ("Bea", "ruined", "Cole"),
    ("Cole", "provided", "Devi"),
    ("Devi", "transformed", "Ari"),
    ("Ari", "picked", "Bea"),
    ("Bea", "hired", "Cole"),
]
NEW = [
    ("Lina", "mentored", "Otis"),
    ("Kai", "saluted", "Juno"),
    ("Zed", "chauffeured", "Sumi"),
    ("Noor", "escorted", "Tess"),
    ("Adele", "outscored", "Enzo"),
    ("Hugo", "rejoined", "Nia"),
]


def exchange(a, b):
    return [(x, v, y) for (x, _, y), (_, v, _) in zip(a, b, strict=True)]


TRAIN = OLD + NEW + exchange(OLD, NEW) + exchange(NEW, OLD)
NAMES = ["Mira", "Dario", "Kira", "Pavel", "Esme", "Jonas"]
VERBS = [
    "thanked",
    "photographed",
    "invited",
    "congratulated",
    "interviewed",
    "rescued",
]
TEST = [
    (x, VERBS[(j + k) % 6], NAMES[(j + 1) % 6])
    for k in [0, 3]
    for j, x in enumerate(NAMES)
]
TRAIN_FRAMES = [
    "{}.",
    "After the meeting ended, {} while the team waited.",
    "When the visitors arrived, {}.",
]
TEST_FRAMES = [
    "Yesterday, {} near the station.",
    "According to the evening report, {} before the train departed.",
]


def variants(abc):
    a, v, b = abc
    return [
        f"{a} {v} {b}",
        f"{b} was {v} by {a}",
        f"{b} {v} {a}",
        f"{a} was {v} by {b}",
    ]


def prompts(cases, frames):
    return [f.format(s) for f in frames for case in cases for s in variants(case)]


def sources():
    return dict(
        frames=prompts(OLD, TRAIN_FRAMES) + prompts(NEW, TRAIN_FRAMES),
        cross=prompts(TRAIN[12:18], TRAIN_FRAMES) + prompts(TRAIN[18:], TRAIN_FRAMES),
        held=prompts(TEST, TEST_FRAMES),
        bank=prompts(TEST, ["{}."]),
        receipt=prompts(TEST, ["The record states that {}."]),
    )


def archive(directory, name, texts):
    p = directory / name
    if json.loads(p.with_suffix(".json").read_text()) != texts:
        raise ValueError("text order")
    x = (
        np.fromfile(p.with_suffix(".f32"), "<f4")
        .reshape(len(texts), 1024)
        .astype(float)
    )
    if not np.isfinite(x).all() or (np.linalg.norm(x, axis=1) == 0).any():
        raise ValueError(name)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def training(directory):
    ss = sources()
    y = {k: archive(directory, k, ss[k]) for k in ("frames", "cross")}
    train = np.concatenate(
        [
            y[k]
            .reshape(2, 3, 6, 4, 1024)
            .transpose(1, 0, 2, 3, 4)
            .reshape(3, 12, 4, 1024)
            for k in ["frames", "cross"]
        ],
        axis=1,
    )
    return train


def data(directory):
    y = {
        k: archive(directory, k, v)
        for k, v in sources().items()
        if k not in ("frames", "cross")
    }
    return (
        training(directory),
        y["held"].reshape(2, 12, 4, 1024),
        y["bank"].reshape(12, 4, 1024),
        y["receipt"].reshape(12, 4, 1024),
    )


if __name__ == "__main__":
    w = Path(sys.argv[1])
    w.mkdir(parents=True, exist_ok=True)
    ss = sources()
    flat = sum(ss.values(), [])
    assert len(set(flat)) == len(flat) == 480
    for k, v in ss.items():
        # Original files were panel-major, then frame-major.
        (w / (k + ".json")).write_text(json.dumps(v))
