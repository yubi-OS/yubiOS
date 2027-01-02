"""Outcomes for sealed Q51 choices. Resample whole families across all contrasts."""

import sys
from pathlib import Path

import numpy as np
from entropy_math import chain, renyi
from q48_data import digest, save
from q48_model import load
from q49_data import bridge
from q49_model import matrix
from q51_data import N, block
from q51_model import EPS, D, features, margin, slots
from scipy.special import expit, softmax


def paired(i, position=False, block=block):
    _, _, states, ids, _, _, queries = block(i)
    pairs = {}
    for j, (text, t, opening, voice, last) in enumerate(queries):
        if states[t // 2] != "yes":
            continue
        u = ids.index(t)
        k = (u // 2, opening, voice, last if position else last ^ (u % 2))
        pairs.setdefault(k, [None, None])[u % 2] = j
    r = [[j, j + 1] for j in range(0, 10, 2) if states[ids[j] // 2] == "yes"]
    assert len(pairs) == 24 and len(r) == 3
    return np.asarray(list(pairs.values())), np.asarray(r)


def diagnostic(m, orig, events, pair, truth):
    j = pair.ravel()
    a = np.asarray(m)[pair]
    b = a.mean(1)
    s = (a[:, 0] - a[:, 1]) * 0.5
    old = np.asarray(orig)[pair]
    old_s = (old[:, 0] - old[:, 1]) * 0.5
    mask = (np.asarray(events)[j] == truth // 2).reshape(-1, 2)
    both = mask.all(1)
    hit = (a * np.array([1, -1]) > EPS) & mask
    np.testing.assert_array_equal(hit.all(1), (s > abs(b) + EPS) & both)
    return {
        "calls": int(hit.sum()),
        "complete": int(hit.all(1).sum()),
        "swaps": int(((a[:, 0] < -EPS) & (a[:, 1] > EPS) & both).sum()),
        "collapse": int(((a.prod(1) > 0) & (abs(a).min(1) > EPS) & both).sum()),
        "eventMiss": int((~mask).sum()),
        "valid": int(both.sum()),
        "positive": int(((s > EPS) & both).sum()),
        "b2": float((b[both] ** 2).sum()),
        "s": float(s[both].sum()),
        "sChange2": float(((old_s[both] - s[both]) ** 2).sum()),
        "signalLost": int(((old_s > EPS) & (s <= EPS) & both).sum()),
        "signalGained": int(((old_s <= EPS) & (s > EPS) & both).sum()),
    }


def diagnostics(i, out, z, model, block=block):
    _, _, _, ids, y, first, _ = block(i)
    p, r = paired(i, block=block)
    g = paired(i, True, block)[0]
    d = {}
    for name, pair in [("fixedRoster", p), ("fixedPosition", g), ("return", r)]:
        back = name == "return"
        margins = out["returnMargins" if back else "m"]
        truth = (
            pair.ravel() if back else np.array([ids.index(y[j]) for j in pair.ravel()])
        )
        events = np.array(out["read"]["base"]) // 2 if back else out["events"]
        d[name] = {
            k: diagnostic(
                m,
                margins[
                    "direct"
                    if k in ("direct", "factor", "rawVoice", "subjectOnly")
                    else "uncorrected"
                ],
                events,
                pair,
                truth,
            )
            for k, m in margins.items()
        }
    # Empirical call calibration under a fixed temperature, never optimized on this panel.
    eligible = [j for j in first if j in p]
    target = np.array([ids.index(y[j]) for j in eligible])
    d["brier"] = {}
    for arm in ["base", model["proposal"]]:
        m = np.array(out["m"][arm])[eligible]
        same = np.array(out["events"])[eligible] == target // 2
        # A unit-response factor score has different units from cosine.
        scale = 1 if arm == "factor" else 32
        d["brier"][arm] = float(
            np.mean(np.where(same, (expit(scale * m) - (target % 2 == 0)) ** 2, 1.0))
        )
    # Conditional entropy of the receiver distribution on the eligible return bank.
    sim = z[242 + r.ravel()] @ z[:100].reshape(5, 20, -1)[:, :4].reshape(20, -1).T
    prob = softmax(32 * sim, axis=1).reshape(-1, 5, 2, 2)
    d["chain"] = chain(prob).mean(0).tolist()
    d["renyi2"] = float(renyi(prob.reshape(-1, 20), 2).mean())
    return d


def old_decoder(root, model):
    texts, bank, decisions, cases = bridge()
    assert texts == load(root / "bridge.json")
    z = matrix(root, "bridge")
    k = np.concatenate(
        [z[:288].reshape(-1, 4, 1024), matrix(root, "extra").reshape(-1, 16, 1024)],
        axis=1,
    )
    f = features(z[288:], k, np.load(root / "means.npy"), True)
    truth = np.array([bank.index(tuple(c["expected"])) for c in cases])
    valid = np.array(
        [
            a["proposals"]["full"] == b["expected"]
            for a, b in zip(decisions, cases, strict=True)
        ]
    )
    out = {"n": len(cases), "ordered": int(valid.sum())}
    for arm in ["base", model["receiver"]]:
        v = slots(f, margin(f, model["fit"][1], arm)).reshape(-1, 2)
        hits = v == truth[:, None]
        hits[:, 0] &= valid
        out[arm] = hits.sum(0).tolist()
    return out


def aggregate(rows):
    result = {}
    for key in sorted(set().union(*(r.keys() for r in rows))):
        a = [r.get(key, 0) for r in rows]
        result[key] = (
            aggregate(a) if isinstance(a[0], dict) else np.sum(a, axis=0).tolist()
        )
    return result


def ratio_bounds(numerator, denominator):
    """A resample without valid events cannot establish the contrast gate."""
    if np.any(denominator <= 0):
        return [None, None]
    return np.quantile(numerator / denominator, [0.025, 0.975]).tolist()


def report(root, N=N, D=D, block=block, start=0, decoder_model=None):
    model = load(D / "model.json")
    reports = load(root / "reports.json")[start : start + N]
    assert len(reports) == N
    rows = [
        diagnostics(i, load(root / f"{i}.blind"), matrix(root, i), model, block)
        for i in range(start, start + N)
    ]
    save(root / "contrasts.json", rows)
    totals = aggregate(reports)
    diag = aggregate(rows)
    for key in ["chain", "renyi2"]:
        diag[key] = (np.asarray(diag[key]) / N).tolist()
    for key in diag["brier"]:
        diag["brier"][key] /= N
    delta = {}

    def vector(field):
        return np.array([field(r) for r in reports])

    for panel in ["primary", "names", "transfer", "oneway"]:
        for tag, a, b in [
            ("oriented", ("new", "oriented"), ("base", "oriented")),
            ("delivered", ("new", "new"), ("base", "old")),
            ("verified", ("new", "verified"), ("base", "verified")),
            ("fixedVerified", ("new_otherOrder", "verified"), ("base", "verified")),
            ("fixedClaim", ("new_otherOrder", "old"), ("base", "old")),
            ("receiver", ("base", "new"), ("base", "old")),
            ("proposal", ("new", "old"), ("base", "old")),
            ("queue", ("new", "old"), ("new_otherOrder", "old")),
        ]:
            delta[panel + "_" + tag] = vector(
                lambda r, panel=panel, a=a, b=b: (
                    r[panel][a[0]][a[1]] - r[panel][b[0]][b[1]]
                )
            )
    for budget in (8, 12, 16):
        for n in (1, 2):
            delta[f"cost{budget}_{n}"] = vector(
                lambda r, budget=budget, n=n: (
                    r[f"cost{budget}_{n}"]["new"] - r[f"cost{budget}_0"]["new"]
                )
            )
    for stage, chosen in [
        ("fixedRoster", model["proposal"]),
        ("return", model["receiver"]),
    ]:
        delta[stage + "_positive"] = np.array(
            [
                r[stage][chosen]["positive"] - r[stage]["uncorrected"]["positive"]
                for r in rows
            ]
        )
        delta[stage + "_squaredBias"] = np.array(
            [r[stage][chosen]["b2"] - r[stage]["uncorrected"]["b2"] for r in rows]
        )
    if model["proposal"] == "factor":
        for tag in ("positive", "squaredBias"):
            key = "positive" if tag == "positive" else "b2"
            delta["fixedRoster_" + tag] = np.array(
                [
                    r["fixedRoster"]["factor"][key] - r["fixedRoster"]["direct"][key]
                    for r in rows
                ]
            )
        delta["fixedDirect"] = vector(
            lambda r: (
                r["primary"]["new_on_direct"]["verified"]
                - r["primary"]["direct"]["verified"]
            )
        )
        for arm in ["direct", "projected"]:
            for key in ["oriented", "new"]:
                delta[arm + "_" + key] = vector(
                    lambda r, arm=arm, key=key: (
                        r["primary"]["new"][key] - r["primary"][arm][key]
                    )
                )
        delta["validPairs"] = np.array(
            [r["fixedRoster"]["direct"]["valid"] for r in rows]
        )
    mat = np.array(list(delta.values())).T
    rng = np.random.default_rng(510051)

    def draw():
        draws = rng.integers(N, size=(1000, N))
        weights = np.zeros((1000, N))
        np.add.at(weights, (np.arange(1000)[:, None], draws), 1)
        return weights @ mat

    samples = np.vstack([draw() for _ in range(50)])
    ci = np.quantile(samples, [0.025, 0.975], axis=0)
    intervals = {
        k: [float(v.sum()), *ci[:, j].tolist()]
        for j, (k, v) in enumerate(delta.items())
    }
    p = totals["primary"]
    assert p["base"]["checks"] == 8 * N and p["new"]["checks"] <= 8 * N
    gain = intervals["primary_delivered"]
    gates = {
        "delivery": gain[1] > 0 and gain[0] >= 0.03 * 6 * N,
        "orientation": intervals["primary_oriented"][1] > 0,
        "budget": p["new"]["checks"] <= p["base"]["checks"],
        "verifiedOnly": all(
            status == "yes" or not n
            for fam in load(root / "receipts.json")
            for logs in fam.values()
            for _, _, status, n in logs
        ),
    }
    mechanism = {
        "squaredBias": intervals["fixedRoster_squaredBias"][0] < 0,
        "positiveContrast": intervals["fixedRoster_positive"][1] > -0.01 * 24 * N,
        "fixedSelection": intervals["primary_fixedVerified"][1] > 0,
    }
    if "fixedDirect" in intervals:
        mechanism["fixedSelection"] = intervals["fixedDirect"][1] > 0
        for field in ("positive", "squaredBias"):
            k = "fixedRoster_" + field
            denominators = samples[:, list(delta).index("validPairs")]
            estimate = (
                intervals[k][0] / intervals["validPairs"][0]
                if intervals["validPairs"][0]
                else None
            )
            bound = ratio_bounds(samples[:, list(delta).index(k)], denominators)
            intervals[k + "PerValidPair"] = [estimate, *bound]
        lower = intervals["fixedRoster_positivePerValidPair"][1]
        mechanism["positiveContrast"] = lower is not None and lower > -0.01
    transfer = all(
        intervals[t + "_" + k][0] > 0
        for t in ["transfer", "oneway"]
        for k in ["oriented", "delivered"]
    )
    return {
        "n": N,
        "totals": totals,
        "diagnostics": diag,
        "deltaAnd95": intervals,
        "passed": all(gates.values()),
        "gates": gates,
        "mechanism": mechanism,
        "transfer": transfer,
        "decoder": old_decoder(root, decoder_model or model),
        "digests": {
            s: digest(root / f"{s}.json")
            for s in ["reports", "receipts", "contrasts", "blind"]
        },
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    save(root / "results.json", report(root))
