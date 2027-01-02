"""Re-embed only what the interventional decoder emitted and repeat the fixed read."""

import json, sys
from pathlib import Path
from group_attention import Reader, decode
from group_math import trace
from group_bank import archive, data
from review_bank import record
import numpy as np


def run(w, d):
    T, _, B, _ = data(w)
    model = Reader(T)
    rows = json.loads((d / "cross-attention.json").read_text())
    texts = list(dict.fromkeys(t for v in rows.values() for t in v if t.strip()))
    ref = dict(zip(texts, archive(w, "intervention", texts), strict=True))
    res = dict(bank=record(w / "intervention.json", True))
    for k, v in rows.items():
        x = np.stack([ref[t] if t.strip() else np.zeros(1024) for t in v])
        ok = np.linalg.norm(x, axis=1) > 0
        ids = np.full(len(v), -1)
        ids[ok] = decode(model.logits(x[ok], B), "relative")[0]
        res[k] = dict(ids=ids.tolist(), trace=trace(x))
    (d / "cross-return.json").write_text(json.dumps(res, indent=2) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
