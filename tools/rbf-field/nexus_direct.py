"""Independent native Q43 replay using direct 1,024-coordinate distances.

Run python tools/rbf-field/nexus_direct.py nx nx/direct.json. Reads only the
source and feedback embedding caches and frozen proposals. No labels, score
files, Gram matrices or shared geometry code are used.
"""

import hashlib
import itertools
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

TOLERANCE = 1e-10
COLUMNS = (
    "sign_reverse_positive",
    "p_reverse",
    "log_odds_reverse",
    "max_abs_step_log_odds_error",
    "max_abs_step_mean_squared_norm_error",
)


def bank(folder, prefix):
    vectors = {}
    for path in sorted(folder.glob(f"{prefix}*.json")):
        if not path.stem.removeprefix(prefix).isdigit():
            continue
        names = json.loads(path.read_text())
        data = np.fromfile(path.with_suffix(".f32"), dtype="<f4")
        rows = data.reshape(len(names), 1024).astype(np.float64)
        for name, row in zip(names, rows, strict=True):
            norm = np.linalg.norm(row)
            if name in vectors or not np.isfinite(norm) or not norm:
                raise ValueError(f"duplicate or invalid embedding in {path}")
            vectors[name] = row / norm
    if not vectors:
        raise ValueError(f"no {prefix} embedding batches")
    return vectors


def orientations(options):
    """Recover the two hypotheses from participant fields, not list offsets."""
    if len(options) != 9 or not all(o.get("frame") for o in options):
        return None
    frames = [o["frame"] for o in options]
    roles = [(f["actor"], f["recipient"]) for f in frames]
    forward = roles[0]
    reverse = forward[::-1]
    if forward == reverse or Counter(roles) != {forward: 8, reverse: 1}:
        return None
    lone = roles.index(reverse)
    if frames[lone] != dict(frames[0], actor=reverse[0], recipient=reverse[1]):
        return None
    swap = dict(zip(forward, reverse))
    expected = re.sub(
        r"\b[A-Za-z]+\b", lambda m: swap.get(m[0], m[0]), options[0]["text"]
    )
    if options[lone]["text"] != expected:
        return None
    return [i for i, pair in enumerate(roles) if pair == forward], lone


def evaluate(source, refs, balance, steps):
    """After grouping, the singleton occupies the final row of refs."""
    prior = np.ones(len(refs))
    if balance:
        prior[:-1] /= len(refs) - 1

    def measure(state, s):
        exponents = -s * 0.5 * np.square(refs - state).sum(axis=1)
        weights = prior * np.exp(exponents - exponents.max())
        weights /= weights.sum()
        mean = np.sum(weights[:, None] * refs, axis=0)
        odds = np.log(weights[-1]) - np.log(weights[:-1].sum())
        return weights, mean, odds

    grid = np.geomspace(1.0, 128.0, steps + 1)
    state = source.copy()
    w, m, logit = measure(state, grid[0])
    err_odds = err_norm = 0.0
    for s, t in itertools.pairwise(grid):
        state += (1 - s / t) * (m - state)
        v, n, next_logit = measure(state, t)
        # Within the non-singleton group, reweighting different wordings
        # subtracts a forward KL from the frozen-mean log-odds increment.
        a = w[:-1] / w[:-1].sum()
        b = v[:-1] / v[:-1].sum()
        center = np.sum(a[:, None] * refs[:-1], axis=0)
        spread = (1 - center @ center) / 2
        feedback = (w[-1] - 0.5) * np.sum((refs[-1] - center) ** 2)
        kl = a @ (np.log(a) - np.log(b))
        prediction = (t - s) * (spread + feedback) - kl
        err_odds = max(err_odds, abs(next_logit - logit - prediction))
        jeffreys = (v - w) @ (np.log(v) - np.log(w))
        growth = 2 * jeffreys / (t - s) + np.sum((n - m) ** 2)
        err_norm = max(err_norm, abs(n @ n - m @ m - growth))
        w, m, logit = v, n, next_logit
    sign = 0 if abs(w[-1] - 0.5) <= TOLERANCE else int(np.sign(logit))
    return [sign, float(w[-1]), float(logit), float(err_odds), float(err_norm)]


def verify(folder):
    source, feedback = bank(folder, "source"), bank(folder, "feedback")
    groups = json.loads((folder / "proposals.json").read_text())
    rows = {}
    counts = Counter()
    maxima = dict.fromkeys(COLUMNS[-2:], 0.0)
    for text, x in source.items():
        key = hashlib.sha256(text.encode()).hexdigest()
        g = groups[key]
        options = g["options"]
        split = orientations(options) if g["route"] == "event" else None
        if split is None:
            rows[key] = {
                "skip": "non-event" if g["route"] != "event" else "invalid list"
            }
            counts["skipped"] += 1
            continue
        counts["eligible"] += 1
        main, lone = split
        refs = np.array([feedback[options[i]["text"]] for i in main + [lone]])
        pair = refs[[0, -1]]
        record = {}
        for steps in (7, 28):
            result = {
                "caption": evaluate(x, refs, False, steps),
                "direction": evaluate(x, refs, True, steps),
                "pair": evaluate(x, pair, True, steps),
            }
            for row in result.values():
                for col, error in zip(COLUMNS[-2:], row[-2:], strict=True):
                    maxima[col] = max(maxima[col], error)
            counts[f"initial_to_reverse_{steps}"] += (
                result["caption"][0] == -1 and result["direction"][0] == 1
            )
            counts[f"tied_prior_comparisons_{steps}"] += (
                result["caption"][0] == 0 or result["direction"][0] == 0
            )
            record[str(steps)] = result
        rows[key] = {"steps": record}
    if set(rows) != set(groups):
        raise ValueError("source and proposal keys differ")
    return {
        "columns": COLUMNS,
        "tolerance_on_mass": TOLERANCE,
        "counts": counts,
        "maxima": maxima,
        "rows": rows,
    }


if __name__ == "__main__":
    result = verify(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)
        + "\n"
    )
