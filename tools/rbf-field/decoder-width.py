"""Train one prespecified Q13 arm on a shared BGE-M3 bank."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from decoder import experiment


def train(work, output, coordinates):
    archive = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
    source = json.loads((archive/"decoder-budget.json").read_text())
    data = (work/"vectors.f32").read_bytes()
    rows = json.loads((work/"rows.json").read_text())
    original_bank = hashlib.sha256(data).hexdigest() == source["input_f32_sha256"]
    baseline = [json.loads(s) for s in (archive/"decoder-budget-outputs.jsonl").read_text().splitlines()]
    if [r["term"] for r in rows if r["split"] == "field"] != [r["term"] for r in baseline]:
        raise ValueError("field term alignment")
    if coordinates == "48" and original_bank:
        predictions = [dict(term=r["term"], text=r["256"]["text"]) for r in baseline]
    else:
        bank = np.frombuffer(data, dtype="<f4").reshape(len(rows), 1024)
        predictions = experiment(bank, rows, checkpoint=None, all_direct=True, token_limit=256,
                                 coordinates=coordinates)
    output.mkdir(parents=True, exist_ok=True)
    destination = output / f"width-{coordinates}.json"
    temporary = destination.with_suffix(".tmp")
    temporary.write_text(json.dumps(predictions) + "\n")
    temporary.replace(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("coordinates", choices=["48","96","192","rank","ambient"])
    args = parser.parse_args()
    train(args.work, args.output, args.coordinates)
