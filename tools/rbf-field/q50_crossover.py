"""Exploratory decomposition after the locked Q50 decision. No further fits."""

import numpy as np
from q48_data import save
from q50_data import N
from q50_model import D, load


def compare():
    d = load(D / "delivery.json")
    ix = np.random.default_rng(5019).integers(N, size=(20000, N))
    out = {}

    def delta(a, b):
        diff = np.asarray(a) - np.asarray(b)
        return [
            int(diff.sum()),
            float(diff.mean()),
            *np.quantile(diff[ix].mean(1), [0.0125, 0.9875]).tolist(),
        ]

    def by(queue, arm, item):
        return [b[arm][item] if arm else b[item] for b in d[queue]["blocks"]]

    for baseline in ("value", "gap", "uniform"):
        z = {}
        for metric in ("yes", "distinct"):
            z[metric] = delta(by("transport", None, metric), by(baseline, None, metric))
        for arm in ("oldNearest", "scalar", "gated", "q49"):
            for metric in ("correct", "distinct"):
                z[arm + "_" + metric] = delta(
                    by("transport", arm, metric), by(baseline, arm, metric)
                )
        out[baseline] = z
    return out


if __name__ == "__main__":
    save(D / "crossover.json", compare())
