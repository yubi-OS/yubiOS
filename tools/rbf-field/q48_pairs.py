"""Retrospective paired-margin diagnostic. Requires the true pair, never a deployable rule."""
from pathlib import Path
import sys
import numpy as np
from q48_data import D, TEST, save
from q48_model import READERS, inputs, load, reference, scores


def pairs(root, folder):
    ref, lock = reference(root), load(folder/"model.json")
    back = load(folder/"back.json")["blocks"]
    result = {}
    for i, frozen in zip(TEST, back, strict=True):
        x, k, ids, *_ = inputs(root, i)
        base, _ = scores(ref, x[:96], k, lock)
        for n in READERS:
            logits = base[n]
            assert np.array_equal(logits.argmax(1), frozen["pred"][n][:96])
            # [true local event, direction, frame, candidate event, candidate direction]
            z = logits.reshape(12, 8, 10)[ids].reshape(5, 2, 8, 5, 2)
            winners = z.reshape(5, 2, 8, 10).argmax(-1)
            a = np.arange(5)
            local = z[a, :, :, a, :]
            margin = local[..., 0]-local[..., 1]
            # Conditional two-way matching cancels any shared additive order bias.
            role = (margin[:, 0]-margin[:, 1])/2
            bias = (margin[:, 0]+margin[:, 1])/2
            assert np.allclose(role-abs(bias), np.minimum(margin[:, 0], -margin[:, 1]))
            valid = (winners//2 == a[:, None, None]).all(1)
            collapse = (winners[:, 0] == winners[:, 1]) & valid
            swap = (winners[:, 0]%2 == 1) & (winners[:, 1]%2 == 0) & valid
            both = valid & ~collapse & ~swap
            assert (role[both] > 0).all() and (role[swap] < 0).all()
            record = result.setdefault(n, [])
            record.append([int(mask.sum()) for mask in
                           (both, collapse, swap, ~valid, role > 0, role == 0,
                            collapse & (role > 0))])
    return {n: dict(zip(("both", "collapse", "swapped", "other", "oracleAssignment",
                        "ties", "correctedCollapse"), np.sum(rows, axis=0).tolist()))
            for n, rows in result.items()}


if __name__ == "__main__":
    result = pairs(Path(sys.argv[1]), D)
    if "--write" in sys.argv:
        save(D/"pairs.json", result)
    else:
        assert result == load(D/"pairs.json")
