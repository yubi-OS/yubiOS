"""Matched single-seed output-budget test on the full-circle bank."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

import numpy as np

from decoder import experiment, words


def run(bank, rows, output):
    field = [r for r in rows if r["split"] == "field"]
    refs = [r for r in rows if r["split"] == "reference"]
    report = {"seed": 34210, "arms": {}, "input_f32_sha256": hashlib.sha256(bank.tobytes()).hexdigest()}
    records = [{"term": r["term"], "source_tokens": len(words(r["text"]))} for r in field]
    for limit in (40, 256):
        checkpoint = output / "decoder-256.pt" if limit == 256 else None
        preds = experiment(bank, rows, checkpoint, all_direct=True, token_limit=limit)
        scores, lengths = [], []
        for row, pred, rec in zip(field, preds, records, strict=True):
            assert row["term"] == pred["term"]
            # Q11 lexical endpoint. Decoder length uses its own punctuation-aware tokenizer.
            a, b = (Counter(re.findall(r"[a-z0-9]+", s.lower())) for s in (row["text"], pred["text"]))
            score = 2 * sum((a & b).values()) / max(1, a.total() + b.total())
            length = len(words(pred["text"]))
            scores.append(score)
            lengths.append(length)
            rec[str(limit)] = {"text": pred["text"], "token_f1": score, "output_tokens": length}
        report["arms"][limit] = {
            "training_targets_clipped": sum(len(words(r["text"])) > limit for r in refs),
            "heldout_sources_above_budget": sum(r["source_tokens"] > limit for r in records),
            "max_output_tokens": max(lengths), "median_output_tokens": float(np.median(lengths)),
            "outputs_over_40": sum(n > 40 for n in lengths), "mean_token_f1": float(np.mean(scores))}
    report["training_max_tokens"] = max(len(words(r["text"])) for r in refs)
    report["heldout_max_tokens"] = max(r["source_tokens"] for r in records)
    report["checkpoint_sha256"] = hashlib.sha256((output / "decoder-256.pt").read_bytes()).hexdigest()
    (output / "decoder-budget.json").write_text(json.dumps(report, indent=2)+"\n")
    (output / "decoder-budget-outputs.jsonl").write_text("".join(json.dumps(r)+"\n" for r in records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    run(np.fromfile(args.work/"vectors.f32", dtype="<f4").reshape(-1, 1024),
        json.loads((args.work/"rows.json").read_text()), args.output)
