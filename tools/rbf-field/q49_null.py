"""Supplemental development-only null grid. Never load new test vectors or labels."""

import sys
from collections import Counter
from pathlib import Path

from q49_data import save
from q49_model import train

if __name__ == "__main__":
    root, order, out = map(Path, sys.argv[1:4])
    report = {}
    for kind in ("role", "grammar"):
        rows = []
        for seed in range(49060, 49072):
            rows.append(train(root, order, kind, seed))
            print(kind, rows[-1], flush=True)
        report[kind] = {"runs": rows, "selected": Counter(row["rank"] for row in rows)}
    save(out, report)
