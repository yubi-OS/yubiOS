"""Exploratory reallocation, evaluated only after the fixed-schedule audit."""

import argparse
import numpy as np
from q45_policy import read
from q46_model import bank, matrix, historical, load
from q46_audit import report
from q47_model import D, REF, HEADS
from q47_freeze import roots, pay
from q47_data import N


def explore(plans, back, start):
    changes = []
    logs = []
    for i, (p, b) in enumerate(zip(plans, back), start):
        w, _ = roots(i)
        k, ids = bank(w)
        score = read(historical(REF), matrix(w, "queries"), k)[0]["native"]
        gap = np.diff(np.sort(score, axis=1)[:, -2:], axis=1).ravel()
        chance = np.array(p["probs"])[np.arange(len(k)), p["rules"]["selected"], 0]
        order = np.argsort(-gap * chance[score.argmax(1) // 2], kind="stable")
        assert np.array_equal(ids[score.argmax(1)], p["first"])
        trial = pay(i, dict(p, fixed=order.tolist()))["fixed"]
        original = load(D / "paid.json")[i]["fixed"]
        block = []
        for arm in (original, trial):
            sent = arm["sent"]
            good = sum(
                all(
                    b["returns" if g < 2 else "alternate"][r][2 * t + 1 - g % 2] == t
                    for r in HEADS
                )
                for t, g, _, _ in sent.values()
            )
            block.append(
                [
                    len(sent),
                    len(set(t for t, *_ in sent.values())),
                    good,
                    sum(n for _, _, n, _ in sent.values()),
                    sum(len(text.encode()) for *_, text in sent.values()),
                ]
            )
        changes.append(block)
        logs.append(trial["log"])
    a = np.array(changes)
    d = a[:, 1, 2] - a[:, 0, 2]
    draws = np.random.default_rng(477).choice(d, (50000, len(d))).mean(1) / 96
    return dict(
        checksPerArm=len(d) * 48,
        fixed=a[:, 0].sum(0),
        trial=a[:, 1].sum(0),
        deliveryGain=d.mean() / 96,
        ci=np.quantile(draws, [0.025, 0.975]),
        trialLog=logs,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    assert (D / "results.json").is_file()
    plans = load(D / "predict.json")
    back = load(D / "back.json")
    report(
        D,
        "queue",
        dict(
            primary=explore(plans[:N], back[:N], 0),
            transfer=explore(plans[N:], back[N:], N),
        ),
        ap.parse_args().write,
    )
