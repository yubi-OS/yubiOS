"""Independent mixed-panel tally after sealing. No evaluator or source logs required."""

import json
from pathlib import Path

import numpy as np
from q52_data import N, block
from q52_model import Reader
from scipy.spatial.distance import cdist


def _nearest(x, bank, *, returning=False):
    """Unit-vector squared distances are twice the cosine dissimilarities."""
    d = cdist(x, bank.reshape(-1, 1024), "sqeuclidean").reshape(len(x), 5, 20)
    distance = d[:, :, :4].min(2)
    event = distance.argmin(1)
    selected = d[np.arange(len(x)), event]
    role = (
        selected[:, :4].reshape(-1, 2, 2).min(2)
        if returning
        else selected[:, 4:].reshape(-1, 2, 2, 4).min((1, 3))
    )
    ambiguous = (distance <= distance.min(1, keepdims=True) + 2e-10).sum(1) > 1
    abstain = ambiguous | (abs(role[:, 0] - role[:, 1]) <= 2e-10)
    return np.where(abstain, -1, 2 * event + role.argmin(1)).tolist()


def _queue(pool, claims, rank):
    """One row from each slot per pass, in rank order across slots."""
    rows = sorted((j for j in pool if claims[j] >= 0), key=rank.__getitem__)
    chosen = []
    while rows and len(chosen) < 8:
        seen = set()
        remaining = []
        for j in rows:
            if claims[j] in seen:
                remaining.append(j)
            else:
                chosen.append(j)
                seen.add(claims[j])
        rows = remaining
    return chosen[:8]


def _same(actual, recorded, i, field):
    if actual != recorded:
        raise ValueError(f"mixed recount differs at block {i}, {field}")


def count(root, start, stop):
    """Return sums over [start, stop). Each array uses baseline then candidate.

    The crossover axes are queue, claim, and (for delivery) receiver. Verification
    here is the fixture's truth condition, independent of the EV02 packet path.
    """
    if not 0 <= start < stop <= N:
        raise ValueError("invalid block range")
    root = Path(root)
    reader = Reader(root / "reader.npz")
    oriented = np.zeros(2, int)
    checks = np.zeros(2, int)
    verified = np.zeros((2, 2), int)
    delivered = np.zeros((2, 2, 2), int)
    for i in range(start, stop):
        sealed = json.loads((root / f"{i}.blind").read_text())
        path = root / f"pair{i - i % 2}.f32"
        raw = np.fromfile(path, "<f4").reshape(2, 168, 1024)[i % 2].astype(float)
        norms = np.linalg.norm(raw, axis=1, keepdims=True)
        if not np.isfinite(norms).all() or (norms <= 1e-10).any():
            raise ValueError(f"bad vector in block {i}")
        z = raw / norms
        k = z[:100].reshape(5, 20, 1024)
        bank = raw[:100].reshape(k.shape)
        _, pools, events, state, ids, probes = block(i)
        pool = pools["mixed"]
        target = {
            j: events[t]
            for j in pool
            if (t := probes[j][1]) >= 0 and state[t // 2] == "yes"
        }
        _same(len(set(target.values())), 6, i, "eligible directions")
        _same(len(target), 6, i, "eligible rows")
        nearest = dict(zip(pool, _nearest(z[100:158][pool], k), strict=True))
        selected = {j: reader.propose(raw[100 + j], bank)["slot"] for j in pool}
        switched = [nearest[j] != selected[j] for j in pool]
        _same(switched, [sealed["switched"][j] for j in pool], i, "switches")
        reads = [
            _nearest(z[158:], k, returning=True),
            [reader.readback(x, bank) for x in raw[158:]],
        ]
        for arm, predicted in zip(("nearest", "shrink"), reads, strict=True):
            _same(predicted, sealed["read"][arm], i, arm + " return")
        queues = []
        hits = []
        for a, (arm, claims) in enumerate(
            [("nearest", nearest), ("selector", selected)]
        ):
            _same(claims, {j: sealed["slots"][arm][j] for j in pool}, i, arm)
            rank = sealed["ranks"]["new" if a and any(switched) else "old"]
            rows = _queue(pool, claims, rank)
            _same(rows, sealed["plans"]["mixed"][arm], i, arm + " purchases")
            queues.append(rows)
            checks[a] += len(rows)
            correct = {
                j: claims[j]
                for j, truth in target.items()
                if claims[j] >= 0 and events[ids[claims[j]]] == truth
            }
            oriented[a] += len(correct)
            hits.append(correct)
        for q, rows in enumerate(queues):
            for a, correct in enumerate(hits):
                paid = {correct[j] for j in rows if j in correct}
                verified[q, a] += len(paid)
                for r, predictions in enumerate(reads):
                    delivered[q, a, r] += sum(predictions[u] == u for u in paid)
    return {
        "eligible": 6 * (stop - start),
        "oriented": oriented.tolist(),
        "checks": checks.tolist(),
        "verified": verified.diagonal().tolist(),
        "delivered": [int(delivered[a, a, a]) for a in range(2)],
        "verifiedByOrderClaim": verified.tolist(),
        "deliveredByOrderClaimReceiver": delivered.tolist(),
    }
