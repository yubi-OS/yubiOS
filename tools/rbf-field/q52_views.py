"""Q52. Fit reference geometry first. Only run() accesses the held-out panels."""

import sys
from pathlib import Path

import numpy as np
from q48_data import digest, save
from q48_math import check_lens
from q48_model import load
from q50_model import margins
from q51_geometry import frames, redistribute
from q51_model import D as HISTORY
from q52_fit import fit
from q52_model import bank_inputs, receive, route, scores, slots, unit
from scipy.special import logsumexp, softmax


def prepare(history_root, root):
    """Project history into each frame before fitting, including its calibration."""
    _, ops, means = frames(history_root)
    receivers = load(HISTORY / "frames.json")
    arrays = {}
    for tag, op in ops.items():
        model = fit(history_root, op=op)
        receiver = receivers[tag][1]
        model.update(
            means=means[tag],
            shrink=receiver["shrink"],
            sentence=receiver["sentence"],
        )
        for key, val in model.items():
            if not np.isfinite(val).all():
                raise ValueError(f"Invalid reference fit in {tag}/{key}")
            arrays[f"{tag}/{key}"] = val
    root.mkdir(parents=True, exist_ok=True)
    path = root / "views.npz"
    np.savez(path, **arrays)
    return digest(path)


def _occupancy(x, k, f, selected):
    """RBF log odds are a control. Keep the same baseline margin used in calibration."""
    similarity = (x @ k[:, 4:].reshape(80, -1).T).reshape(len(x), 5, 2, 2, 4)
    logits = logsumexp(32 * similarity, axis=(2, 4))
    mass = softmax(logsumexp(logits, axis=2), axis=1)
    joint = softmax(logits, axis=2) * mass[:, :, None]
    e = f["event"]
    rows = np.arange(len(x))
    within = logits[rows, e]
    rbf = (within[:, 0] - within[:, 1]) / 32
    updated = redistribute(joint, mass, e, selected)
    # Abstentions transport the original joint unchanged.
    abstain = slots(f, selected) < 0
    updated[abstain] = joint[abstain]
    rest = np.arange(len(k))[None, :] != e[:, None]
    np.testing.assert_array_equal(updated[rest], joint[rest])
    return slots(f, rbf), float(abs(updated.sum(2) - mass).max())


def _record(tallies, truth, predictions):
    """Strict slot hits. Every tied event or abstained direction is a miss."""
    for name, pred in predictions.items():
        row = tallies.setdefault(name, {"eligible": 0, "correct": 0, "abstain": 0})
        row["eligible"] += len(truth)
        row["correct"] += int((pred == truth).sum())
        row["abstain"] += int((pred < 0).sum())


def _update(stats, z, weights, groups, target, supported, mass):
    k = z[:100].reshape(5, 20, -1)
    x = z[100:158]
    f = bank_inputs(x, k)
    selected, *_ = route(f, weights)
    residual, *_ = scores(f, weights)
    decisions = {
        "nearest": slots(f, f["base"]),
        "residual": slots(f, residual),
        "selector": slots(f, selected),
    }
    if mass:
        decisions["rbf"], err = _occupancy(x, k, f, selected)
        stats["massError"] = max(stats.get("massError", 0.0), err)
    for name, idx in groups.items():
        _record(
            stats.setdefault(name, {}),
            target[idx],
            {a: sl[idx] for a, sl in decisions.items()},
        )
    before, after = receive(z[158:], k, weights)
    _record(
        stats.setdefault("passive", {}),
        supported,
        {"nearest": before[supported], "shrink": after[supported]},
    )
    # All supported queries once, regardless of purchase or gate. Use both key styles.
    eligible = np.flatnonzero(target >= 0)
    bank = k[f["event"][eligible], 4:].reshape(2 * len(eligible), 8, -1)
    *_, err = margins(x[eligible].repeat(2, 0), bank)
    stats["varianceError"] = max(stats.get("varianceError", 0.0), float(err))


def run(history_root, root):
    """Retrospective only. Construction and role metadata are used to tabulate hits."""
    from q52_data import SPLIT, N, block

    path = root / "views.npz"
    if not path.exists():
        prepare(history_root, root)
    ref, ops, _ = frames(history_root)
    with np.load(path, allow_pickle=False) as stored:
        weights = {
            tag: {
                k.split("/")[1]: stored[k]
                for k in stored.files
                if k.startswith(tag + "/")
            }
            for tag in ops
        }
    result = {"fit": digest(path), "scale": float(ref.Q)}
    for panel, start, stop in [("primary", 0, SPLIT), ("replication", SPLIT, N)]:
        frames_out = {tag: {} for tag in ops}
        gram = 0.0
        for i in range(start, stop):
            raw = np.fromfile(root / f"pair{2 * (i // 2)}.f32", "<f4")
            z = unit(raw.reshape(2, 168, 1024)[i % 2])
            gram = max(gram, float(check_lens(z[100:], z[:100], ref.pole, ref.Q)))
            _, pools, _, states, ids, probes = block(i)
            supported = np.array(
                [j for j, t in enumerate(ids) if states[t // 2] == "yes"]
            )
            target = np.array(
                [
                    ids.index(t) if t >= 0 and states[t // 2] == "yes" else -1
                    for _, t, *_ in probes
                ]
            )
            groups = {
                k: np.array([j for j in pool if target[j] >= 0])
                for k, pool in pools.items()
            }
            assert len(supported) == 6 and all(
                len(v) == (3 if k == "oneway" else 6) for k, v in groups.items()
            )
            for tag, op in ops.items():
                _update(
                    frames_out[tag],
                    op(z),
                    weights[tag],
                    groups,
                    target,
                    supported,
                    tag == "mass",
                )
        result[panel] = {"gramError": gram, "frames": frames_out}
    save(root / "views.json", result)
    return result


if __name__ == "__main__":
    (prepare if "--prepare" in sys.argv else run)(Path(sys.argv[1]), Path(sys.argv[2]))
