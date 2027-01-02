"""Post hoc diagnostics. No effect on fitted coefficients or acquisition."""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
from q48_data import digest, save
from q48_model import load
from q52_data import SPLIT, N, block
from q52_model import EPS, D, Reader, bank_inputs, unit

KINDS = ("former", "names", "transfer")


def diagnose(i, root, w, seal):
    raw = root / f"pair{i - i % 2}.f32"
    path = root / f"{i}.blind"
    if [digest(raw), digest(path)] != seal["blocks"][str(i)]:
        raise ValueError("Changed block")
    row = load(path)
    z = unit(np.fromfile(raw, "<f4").reshape(2, 168, 1024)[i % 2])
    f = bank_inputs(z[100:158], z[:100].reshape(5, 20, -1))
    voice, subject, grammar, _ = (f["residual"] @ w["coef"] + w["intercept"]).T
    np.testing.assert_allclose(
        np.sign(f["order"]) * np.sign(voice) * subject,
        row["margins"]["residual"],
        atol=1e-12,
    )
    np.testing.assert_allclose(grammar, row["grammar"], atol=1e-12)
    _, pools, _, states, ids, probes = block(i)
    result = {}
    for kind in KINDS:
        m = Counter(eligiblePairs=3, valid=0, eventRowMiss=0, eventPairMiss=0)
        ordered = {
            ids.index(t): j
            for j in pools[kind]
            if (t := probes[j][1]) >= 0 and states[t // 2] == "yes"
        }
        assert len(ordered) == 6
        for slot, j in ordered.items():
            if not (f["valid"][j] and f["event"][j] == slot // 2):
                m["eventRowMiss"] += 1
                continue
            _, _, _, v, last = probes[j]
            bits = (
                4 * int(f["order"][j] * (1 - 2 * (last ^ (slot % 2))) <= 0)
                + 2 * int(voice[j] * (1 - 2 * v) <= 0)
                + int(subject[j] * (1 - 2 * (last ^ v)) <= 0)
            )
            m[f"error{bits}"] += 1
            m["grammarPass"] += int(grammar[j] >= 0.45)
            m["switch"] += int(row["switched"][j])
            base = row["slots"]["nearest"][j] == slot
            selected = row["slots"]["selector"][j] == slot
            m["repair"] += int(selected and not base)
            m["harm"] += int(base and not selected)
            m["nearestCorrect"] += int(base)
            m["selectorCorrect"] += int(selected)
            m["residualCorrect"] += int(row["slots"]["residual"][j] == slot)
        for even in sorted(u for u in ordered if not u % 2):
            p = [ordered[even], ordered[even + 1]]
            assert (
                probes[p[0]][3] == probes[p[1]][3]
                and probes[p[0]][4] != probes[p[1]][4]
            )
            if not all(f["valid"][j] and f["event"][j] == even // 2 for j in p):
                m["eventPairMiss"] += 1
                continue
            m["valid"] += 1
            for key in ("direct", "q51b"):
                a, b = (row["margins"][key][j] for j in p)
                bias, s = (a + b) / 2, (a - b) / 2
                m[key + "B2"] += bias**2
                m[key + "S"] += s
                m[key + "Positive"] += int(s > EPS)
                m[key + "Complete"] += int(s > abs(bias) + EPS)
                m[key + "Swaps"] += int(s < -abs(bias) - EPS)
                m[key + "Correct"] += int(a > EPS) + int(b < -EPS)
            for key in ("nearest", "residual", "selector"):
                a, b = (row["slots"][key][j] for j in p)
                m[key + "Complete"] += int(a == even and b == even + 1)
                m[key + "Swaps"] += int(a == even + 1 and b == even)
        result[kind] = m
    return result


def summarize(families):
    m = Counter()
    for r in families:
        m.update(r)
    n = m["valid"]
    out = {
        key: m[key]
        for key in (
            "eligiblePairs",
            "valid",
            "eventRowMiss",
            "eventPairMiss",
            "grammarPass",
            "switch",
            "repair",
            "harm",
        )
    }
    assert n + m["eventPairMiss"] == m["eligiblePairs"]
    for arm in ("direct", "q51b", "nearest", "residual", "selector"):
        a = {k: m[arm + k] for k in ("Correct", "Complete", "Swaps")}
        if arm in ("direct", "q51b"):
            a.update(
                mse=m[arm + "B2"] / n if n else None,
                meanS=m[arm + "S"] / n if n else None,
                positive=m[arm + "Positive"],
            )
        out[arm] = a
    hist = [m[f"error{j}"] for j in range(8)]
    out["errors"] = hist
    out["eventCorrect"] = sum(hist)
    out["cancelling"] = hist[3] + hist[5] + hist[6]
    for k, b in [("order", 4), ("voice", 2), ("subject", 1)]:
        out[k + "Correct"] = sum(hist[j] for j in range(8) if not j & b)
    assert sum(hist) + m["eventRowMiss"] == 2 * m["eligiblePairs"]
    mat = np.array(
        [
            [
                r["valid"],
                r["q51bB2"] - r["directB2"],
                r["q51bPositive"] - r["directPositive"],
            ]
            for r in families
        ]
    )
    rng = np.random.default_rng(520052)
    draws = np.vstack(
        [mat[rng.integers(len(mat), size=(1000, len(mat)))].sum(1) for _ in range(50)]
    )
    for j, k in [(1, "mseDelta"), (2, "positiveFractionDelta")]:
        lo, hi = (
            np.quantile(draws[:, j] / draws[:, 0], [0.025, 0.975]).tolist()
            if (draws[:, 0] > 0).all()
            else (None, None)
        )
        out[k] = [float(mat[:, j].sum() / n) if n else None, lo, hi]
    return out


def run(root):
    assert digest(root / "blind.json") == digest(D / "blind.json")
    assert digest(root / "reader.npz") == load(D / "fit.json")["weights"]
    w = Reader(root / "reader.npz").w
    seal = load(D / "blind.json")
    out = {
        "seal": digest(D / "blind.json"),
        "note": "Post hoc. Direct and q51b scores use matched pairs with both events correct. Other row and factor counts condition on individual event hits. Errors indexed by order 4, voice 2, subject 1. Deltas q51b minus direct, point and 95% bounds, 50000 paired family draws, seed 520052.",
    }
    for panel, start, end in [("primary", 0, SPLIT), ("replication", SPLIT, N)]:
        records = [diagnose(i, root, w, seal) for i in range(start, end)]
        out[panel] = {name: summarize([r[name] for r in records]) for name in KINDS}
    save(root / "diagnosis.json", out)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
