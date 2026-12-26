"""Q53 independent recount from raw sources and frozen probabilities, no model imports."""

import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

# Pin the independent input bytes, including exact occurrence order.
DIGESTS = {
    "train.tsv": "266cf8047149bd1d68138dd30439f3122bff30069740ac6705bb6197d9f1b48e",
    "trial.tsv": "5a88cfb62f8c6bd2a3cce0f2421ba2cb8c2be5ab4a800f6f01e2c64aafb7db56",
    "test_annotated.tsv": "2b8aa806658d6fc23c6824c83776c2d4fee7556000817b5ec0f982861413b7d0",
    "conj.tsv": "6dc560fa1d6c0b7377c499db0b9d400761da1e54fece0d64f3f60f4e392b7545",
    "cb.csv": "e06d30b2e197fe88b9917c049c534df74d35d37eddb2a55f6e7112c56e016401",
    "q53_field.json": "f6b1b1cdf76df2e2a76603d3d421be458fd0e03aa974d6c33a773ea3bd8e27c3",
    "q53_transfer.json": "2f544a4fcb16e2dc1a40662b2bebd4b8481487be2f1dcf5ba9371901e7d5e6e6",
}
VERDICTS = {"entailment": 0, "contradiction": 1, "neutral": 2}


def _source(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGESTS[path.name]:
        raise ValueError(f"Unexpected source {path.name}")
    return path


def _read(root):
    pairs = {}
    labels = {}
    for split in ("train", "trial", "test_annotated"):
        with _source(root / (split + ".tsv")).open(encoding="utf-8", newline="") as f:
            data = list(csv.DictReader(f, delimiter="\t"))
        pairs[split] = [(r["sentence_A"], r["sentence_B"]) for r in data]
        if split == "test_annotated":
            labels["sick"] = [
                VERDICTS[r["entailment_judgment"].casefold()] for r in data
            ]
            labels["disjoint"] = labels["sick"]

    with _source(root / "conj.tsv").open(encoding="utf-8-sig", newline="") as f:
        labels["conj"] = [
            VERDICTS[r["Label"].casefold()] for r in csv.DictReader(f, delimiter="\t")
        ]
    # Custom CommitmentBank subset. At least four fifths in the same bin.
    labels["cb"] = []
    with _source(root / "cb.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            votes = Counter(
                0 if x > 1 else 1 if x < -1 else 2
                for x in map(int, r["Reponses"].split(","))
            )
            verdict, v = votes.most_common(1)[0]
            if 5 * v >= 4 * votes.total():
                labels["cb"].append(verdict)
    for tag in ("field", "transfer"):
        src = _source(Path(__file__).with_name(f"q53_{tag}.json"))
        cases = json.loads(src.read_text(encoding="utf-8"))
        labels[tag] = []
        for case in cases:
            claims = [case[k].strip() for k in ("entails", "contradicts", "unknown")]
            if not case["passage"].strip() or len(set(claims)) != 3 or not all(claims):
                raise ValueError("Invalid claim set")
            labels[tag].extend((0, 1, 2))
    return labels, pairs


def _overlap(rows, reference):
    """Count test rows using literal strings. Exact and reversed can overlap."""
    bank = set(reference)
    seen = {s for pair in bank for s in pair}
    return {
        "rows": len(rows),
        "exact": sum(pair in bank for pair in rows),
        "reversed": sum((h, p) in bank for p, h in rows),
        "novelPair": sum((p, h) not in bank and (h, p) not in bank for p, h in rows),
        "novel": sum(p not in seen and h not in seen for p, h in rows),
        "oneSeen": sum((p in seen) != (h in seen) for p, h in rows),
        "bothSeen": sum(p in seen and h in seen for p, h in rows),
    }


def _prob(x):
    return type(x) in (float, int) and 0 <= x <= 1


def _decision(v):
    if not (
        isinstance(v, list)
        and len(v) == 3
        and all(_prob(x) for x in v)
        and abs(sum(v) - 1) < 1e-6
    ):
        raise ValueError("Invalid probability vector")
    return v.index(max(v))


def _tally(gold, output):
    grid = [[0, 0, 0] for _ in range(3)]
    selected = correct = baseline = 0
    for y, h, c, t in zip(
        gold, output["hybrid"], output["cosine"], output["cut"], strict=True
    ):
        if not (_prob(t) or t == 1.01):
            raise ValueError("Invalid selection threshold")
        guess = _decision(h)
        grid[y][guess] += 1
        baseline += _decision(c) == y
        if h[guess] >= t:
            selected += 1
            correct += guess == y
    scores = []
    for i in range(3):
        # 2TP/(true class support + predicted class support)
        n = sum(grid[i]) + sum(row[i] for row in grid)
        scores.append(2 * grid[i][i] / n if n else 0.0)
    return {
        "eligible": len(gold),
        "hits": sum(grid[i][i] for i in range(3)),
        "cosineHits": baseline,
        "confusion": grid,
        "macroF1": math.fsum(scores) / 3,
        "selected": selected,
        "correctSelected": correct,
    }


def recount(root):
    labels, pairs = _read(root)
    predictions = json.loads((root / "predictions.json").read_text(encoding="utf-8"))
    if set(predictions) != set(labels):
        raise ValueError("Prediction panels do not match the six reference panels")
    result = {k: _tally(y, predictions[k]) for k, y in labels.items()}
    test = pairs["test_annotated"]
    result["overlap"] = _overlap(test, pairs["train"] + pairs["trial"])
    for split in ("train", "trial"):
        result["overlap"][split] = _overlap(test, pairs[split])
    return result
