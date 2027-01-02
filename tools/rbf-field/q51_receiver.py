"""Post-hoc paired decomposition of passive key selection and correction."""

import sys
from pathlib import Path

import numpy as np
from q48_data import save
from q48_model import load
from q51_model import D


def incremental(root):
    receipts = load(root / "receipts.json")
    result = {}
    selected = load(D / "model.json")["receiver"]
    saved = [load(root / f"{i}.blind")["read"] for i in range(len(receipts))]
    for tag in ["primary_base", "primary_new"]:
        rows = []
        for record, arms in zip(receipts, saved, strict=True):
            paid = [s for _, s, status, _ in record[tag] if status == "yes"]
            rows.append(
                [
                    sum(arms[k][s] == s for s in paid)
                    for k in ("base", "uncorrected", selected, "sentence")
                ]
            )
        n = len(rows)
        x = np.asarray(rows)
        # Reuse the same resampling schedule as the primary comparison.
        delta = x[:, [1, 2, 2]] - x[:, [0, 1, 3]]
        rng = np.random.default_rng(510051)
        draws = np.vstack(
            [delta[rng.integers(n, size=(1000, n))].sum(1) for _ in range(50)]
        )
        result[tag] = {
            "nearestPassiveSelectedSentence": x.sum(0).tolist(),
            "changes": delta.sum(0).tolist(),
            "intervals": np.quantile(draws, [0.025, 0.975], axis=0).T.tolist(),
        }
    return result


if __name__ == "__main__":
    root = Path(sys.argv[1])
    save(root / "receiver.json", incremental(root))
