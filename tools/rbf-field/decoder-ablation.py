"""Train paired Q10 decoders and score their held-out texts (see decoder-ablation.mjs)."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

import numpy as np
import torch

from decoder import SEED, experiment

SEEDS = (SEED, SEED + 1, SEED + 2)
ARMS = ("native", "lensed")


def read(path):
    return json.loads(path.read_text())


def unit(matrix):
    array = np.asarray(matrix, dtype=np.float64)
    norm = np.linalg.norm(array, axis=1, keepdims=True)
    if array.ndim != 2 or array.shape[1] != 1024 or not np.isfinite(norm).all() or (norm == 0).any():
        raise ValueError("expected finite nonzero BGE-M3 vectors")
    return array / norm


def token_f1(source, generated):
    def counts(s):
        return Counter(re.findall(r"[a-z0-9]+", s.lower()))
    a, b = counts(source), counts(generated)
    return 2 * sum((a & b).values()) / max(1, a.total() + b.total())


def score(work, output):
    rows = read(work / "rows.json")
    field = [i for i, row in enumerate(rows) if row["split"] == "field"]
    bank = np.asarray(read(work / "bank.json"), dtype="<f4")
    gold = unit(bank[field])
    records = [dict(term=rows[i]["term"], family=rows[i]["family"],
                    gold_sha256=hashlib.sha256(rows[i]["text"].encode()).hexdigest(),
                    seeds={}) for i in field]
    texts = read(work / "texts.json")
    embedded = unit(read(work / "generated-vectors.json"))
    if len(embedded) != len(texts) or len(set(texts)) != len(texts):
        raise ValueError("generated vector bank misaligned")
    lookup = {text: i for i, text in enumerate(texts)}
    for seed in SEEDS:
        for arm in ARMS:
            predictions = read(work / f"{arm}-{seed}.json")
            if [x["term"] for x in predictions] != [x["term"] for x in records]:
                raise ValueError("paired term order changed")
            for j, item in enumerate(predictions):
                text = item["text"]
                metrics = dict(text=text, cosine=float(embedded[lookup[text]] @ gold[j]),
                               token_f1=token_f1(rows[field[j]]["text"], text))
                records[j]["seeds"].setdefault(str(seed), {})[arm] = metrics

    def summarize(items):
        rng = np.random.default_rng(34211)
        draws = rng.integers(0, len(items), size=(10000, len(items)))
        result = {"terms": len(items)}
        for metric in ("cosine", "token_f1"):
            values = np.array([[[row["seeds"][str(s)][arm][metric] for arm in ARMS]
                                for s in SEEDS] for row in items])
            delta = values[:, :, 1] - values[:, :, 0]
            by_term = delta.mean(axis=1)
            result[metric] = dict(native=float(values[:, :, 0].mean()),
                                  lensed=float(values[:, :, 1].mean()),
                                  delta=float(by_term.mean()),
                                  ci95=np.quantile(by_term[draws].mean(axis=1), [.025, .975]).tolist(),
                                  seed_deltas=dict(zip(map(str, SEEDS), delta.mean(axis=0).tolist())))
        return result

    summary = dict(encoder="@cf/baai/bge-m3", source=read(work / "source.json"),
                   embedding_bank_float32_le_sha256=hashlib.sha256(bank.tobytes()).hexdigest(),
                   torch_version=str(torch.__version__), numpy_version=np.__version__,
                   train=404, seeds=SEEDS, distinct_generated_texts=len(texts),
                   all=summarize(records), pilot=summarize(records[:32]), remaining=summarize(records[32:]))
    output.mkdir(parents=True, exist_ok=True)
    (output / "decoder-ablation-scores.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in records))
    (output / "decoder-ablation-summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    commands = parser.add_subparsers(dest="mode", required=True)
    train = commands.add_parser("train")
    train.add_argument("arm", choices=ARMS)
    train.add_argument("seed", choices=SEEDS, type=int)
    commands.add_parser("score").add_argument("output", type=Path)
    args = parser.parse_args()
    if args.mode == "train":
        predictions = experiment(np.asarray(read(args.work / "bank.json")),
                                 read(args.work / "rows.json"), checkpoint=None,
                                 seed=args.seed, native=args.arm == "native", all_direct=True)
        (args.work / f"{args.arm}-{args.seed}.json").write_text(json.dumps(predictions))
    else:
        score(args.work, args.output)
