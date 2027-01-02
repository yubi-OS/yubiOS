"""Q61 diagnostic with known cardinality two and a single report vector.

Only training uses Q60 clock labels to recover the two standalone CLS targets.
At inference the two outputs correspond to first and second textual mention.
This model cannot decide whether a second assertion exists.
"""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_data import SIZE
from q55_freeze import digest
from q60v_panel import ROOT, generate, texts
from q60v_source import split

RIDGE = 0.01
LOCK = "4df9478c1ca753dff42649fcf16b5ec248b8dca54220b1ec7b3d1d472ee1315d"


class Model(NamedTuple):
    center: np.ndarray
    target: np.ndarray
    coef: np.ndarray


def _history():
    """Check source identities and ordered batches against the Q60 receipts."""
    if sha(ROOT / "lists.json") != LOCK:
        raise ValueError("Q60 input receipt drift")
    lock = load(ROOT / "lists.json")
    audit = load(ROOT / "audit.json")
    rows = generate()
    names = texts(rows)
    if (
        sha(ROOT / "audit.json") != lock["audit"]
        or sha(ROOT / "panel.json") != audit["sha256"]
        or load(ROOT / "panel.json") != rows
        or digest("\n".join(names)) != audit["texts"]
    ):
        raise ValueError("Q60 validation history drift")
    batches = {}
    with TemporaryDirectory() as tmp:
        for i in range(0, len(names), SIZE):
            key = f"source{i}"
            path = Path(tmp) / (key + ".json")
            chunks = names[i : i + SIZE]
            save(path, chunks)
            if sha(path) != lock["source"][key][0]:
                raise ValueError("Q60 source order drift")
            batches[key] = (chunks, lock["source"][key][1])
    if batches.keys() != lock["source"].keys():
        raise ValueError("Q60 source inventory drift")
    triples = []
    singles = {r["text"] for r in rows if r["kind"] in ("solo", "evening")}
    for row in rows:
        if row["kind"] not in ("morning_first", "evening_first"):
            continue
        clauses = split(row["text"])
        if (
            not clauses
            or set(clauses) != {"morning", "evening"}
            or next(iter(clauses)) + "_first" != row["kind"]
        ):
            raise ValueError("Q60 assertion order drift")
        triples.append((row["text"], *clauses.values()))
    if len(triples) != 768 or any({t[k] for t in triples} != singles for k in (1, 2)):
        raise ValueError("incomplete standalone targets")
    return batches, triples


def _fit(x, first, second):
    """Centered ridge on the sum loss. Solve in example space in float64."""
    x = unit(x)
    y = np.hstack((unit(first), unit(second)))
    if len(y) != len(x):
        raise ValueError("unaligned source and target rows")
    center = x.mean(0)
    target = y.mean(0)
    z = x - center
    weights = z.T @ np.linalg.solve(z @ z.T + RIDGE * np.eye(len(z)), y - target)
    if not np.isfinite(weights).all():
        raise ValueError("invalid slot parameters")
    return Model(center, target, weights)


def fit(raw):
    """Use the archived Q60 validation source batches without any feedback keys."""
    batches, triples = _history()
    vectors = {}
    for key, (names, expected) in batches.items():
        path = Path(raw) / "validation" / (key + ".f32")
        if sha(path) != expected:
            raise ValueError("Q60 source vector drift " + key)
        rows = np.fromfile(path, "<f4").reshape(len(names), 1024)
        vectors.update(zip(names, rows, strict=True))
    return _fit(*(np.stack([vectors[t] for t in group]) for group in zip(*triples)))


def predict(model, x):
    """Predict both unit-normalized clause vectors using no text or metadata."""
    x = np.asarray(x)
    if x.shape != (1024,) or x.dtype.kind not in "fi":
        raise ValueError("expected a single 1024-coordinate report vector")
    out = (unit(x)[0] - model.center) @ model.coef + model.target
    return unit(out.reshape(2, 1024)).astype("<f4")


def receipt(model):
    """Digest the fitted arrays in a fixed order, independently of archive dates."""
    checksum = hashlib.sha256()
    shapes = ((1024,), (2048,), (1024, 2048))
    for array, shape in zip(model, shapes, strict=True):
        if array.shape != shape or not np.isfinite(array).all():
            raise ValueError("invalid slot parameters")
        checksum.update(array.astype("<f8", copy=False).tobytes(order="C"))
    return {
        "history": "Q60 validation dual reports, both textual orders",
        "lists_sha256": LOCK,
        "training_rows": 768,
        "event_pairs": 384,
        "order": ["first", "second"],
        "given_events": 2,
        "ridge_sum_loss": RIDGE,
        "centering": "unpenalized intercept, unit source and unit targets",
        "output": "two individually normalized 1024-coordinate float32 rows",
        "digest_order": "center, target, coef in row-major little-endian float64",
        "weights_sha256": checksum.hexdigest(),
    }
