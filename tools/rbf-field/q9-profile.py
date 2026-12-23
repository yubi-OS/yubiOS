"""Export a named Q9 source as numeric readings in the decoder checkpoint's frame."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from decoder import export_profile


def source_vector(report_path, work, term):
    report = json.loads(report_path.read_bytes())["readout"]
    archive = Path(__file__).resolve().parents[2]/"papers/data/rbf-field/width/archive-receipts.json"
    binding = json.loads(archive.read_bytes())["arms"]["ambient"]
    raw_rows = (work/"rows.json").read_bytes()
    raw_vectors = (work/"vectors.f32").read_bytes()
    if (hashlib.sha256(raw_rows).hexdigest() != binding["rows_sha256"] or
            hashlib.sha256(raw_vectors).hexdigest() != binding["bank_sha256"]):
        raise ValueError("expected the published Q13 source rows and vector bank")
    rows = json.loads(raw_rows)
    names = [r["term"] for r in rows]
    if names != report["names"] or len(set(names)) != len(names):
        raise ValueError("source bank and Q9 report must have the same unique ordered IDs")
    index = names.index(term)
    if hashlib.sha256(rows[index]["text"].encode()).hexdigest() != report["text_sha256"][index]:
        raise ValueError("source definition digest mismatch")
    vectors = np.frombuffer(raw_vectors, dtype="<f4")
    if vectors.size != 1024*len(names):
        raise ValueError("incorrect source bank dimensions")
    return vectors.reshape(len(names), 1024)[index]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("bank", type=Path)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("term")
    args = parser.parse_args()
    vector = source_vector(args.report, args.bank, args.term)
    print(json.dumps(export_profile(args.checkpoint, vector), indent=2))
