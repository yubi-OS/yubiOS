"""Secondary diagnostic. Hold each message fixed and restrict only the bank voice."""

import argparse
from pathlib import Path
import numpy as np
from scipy.spatial.distance import cdist
from nearest_freeze import raw, unique
from nearest_data import N, block, OUT, FORM
from q45_freeze import load
from q45_data import digest
from q46_audit import report


def controls(root, out):
    # Run only after the primary join. Never feed restricted results into either head.
    check = load(out / "results.json")["comparisons"]
    traces = load(out / "predictions.json")
    hashes = load(out / "vectors.json")
    totals = {form: np.zeros((3, 4), int) for form in FORM}
    for i in range(N):
        _, _, state, ids, permutation = block(i)
        folder = root / str(i)
        for k in ("keys", "messages"):
            f = f"{i}/{k}.f32"
            if digest(root / f) != hashes[f]:
                raise ValueError(f)
        x = raw(folder, "messages", 72)
        keys = raw(folder, "keys", 40)
        dist = cdist(x, keys, "cosine")
        winning_voice = dist.argmin(1) % 2
        winners = np.array(ids)[
            np.stack(
                [
                    unique(m)[0]
                    for m in (
                        dist.reshape(72, 20, 2).min(2),
                        dist[:, ::2],
                        dist[:, 1::2],
                    )
                ],
                1,
            )
        ]
        frozen = np.array(ids)[np.array(traces[i]["local"])]
        np.testing.assert_array_equal(winners[:, 0], frozen[:, 0])
        for j, q in enumerate(permutation):
            t, g = divmod(q, 3)
            if state[t // 2] != "single":
                continue
            n, p = frozen[j, 1:]
            ok = winners[j] == t
            totals[FORM[g]] += np.column_stack(
                [
                    ok,
                    ok & (n == p != t),
                    ~ok & (n == p == t),
                    np.array([winning_voice[j], 0, 1]),
                ]
            )
    for f, v in totals.items():
        r = check[f]["eligible"]
        assert v[0, :3].tolist() == [
            r[k]["numerator"] for k in ("accuracy", "recovery", "jointLoss")
        ]
    return {
        f: dict(zip(["both", "activeOnly", "passiveOnly"], a))
        for f, a in totals.items()
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    report(OUT, "bank_control", controls(args.root, OUT), args.write)
