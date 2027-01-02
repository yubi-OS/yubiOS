"""Q42 controlled source experiment. Freeze the policy before held-out simulation."""

from functools import lru_cache
import importlib
import itertools
import sys

import numpy as np
import relations as r

data = r.data
transfer = importlib.import_module("relation-transfer")
ROOT = data.DATA.parent / "corroboration"
SEEDS = dict(dev=4200, test=4201, transfer=4202, q40=4203)
MODES = (
    "never",
    "greedy",
    "joint",
    "links",
    "all",
    "marginal",
    "shift",
    "dedup",
    "double",
)
N = 32
PRICE = 0.05
EMPTY = "---"


def generate(split, truth):
    """Only the simulator has access to event labels and error rates."""
    rng = np.random.default_rng(SEEDS[split])
    shape = (N, len(truth))
    account = rng.integers(2, size=shape)
    w = truth ^ (rng.random(shape) < 0.26)
    d = account ^ (rng.random(shape) < 0.04)
    e = truth ^ account ^ (rng.random(shape) < 0.03)
    return np.stack([w, d, e], axis=2)


def bank(split):
    if split == "transfer":
        prompts, x, anchors, _ = transfer.inputs()
        names = transfer.NAMES
    else:
        prompts, x, names, anchors = r.inputs(split)
    _, train, roster, refs = r.inputs("train")
    model = r.Pooled(data.rows("train"), train, roster, refs)
    prior = []
    for text, v in zip(prompts, x, strict=True):
        pair = r.bind(text, names)
        _, guess, u, _ = model.infer(v, names, anchors, pair)
        prior.append((guess, float(u[4])))
    return prompts, prior


def outcomes(split, prompts):
    rows = transfer.rows() if split == "transfer" else data.rows(split)
    assert prompts == [row[0] for row in rows]
    return np.array([int(a > b) for _, a, _, b in rows]), [v for _, _, v, _ in rows]


def fit():
    prompts, prior = bank("dev")
    y, _ = outcomes("dev", prompts)
    w, d, e = generate("dev", y).transpose(2, 0, 1)
    cuts = np.quantile([u for _, u in prior], [0.25, 0.5, 0.75])
    bins = np.searchsorted(cuts, [u for _, u in prior])
    right = np.array([a > b for (a, _, b), _ in prior]) == y

    def rate(z):
        return float((z.sum() + 1) / (z.size + 2))

    return dict(
        cuts=cuts.round(9).tolist(),
        prior=[max(0.5, rate(right[bins == i])) for i in range(4)],
        witness=rate(w == y),
        parity=rate((d ^ e) == y),
    )


def observe(h, j, b):
    if not 0 <= j < 3 or h[j] != "-" or b not in (0, 1):
        raise ValueError("expected fresh bit")
    return h[:j] + str(b) + h[j + 1 :]


def solve(fit, k, actor, mode, likelihood=None, price=PRICE):
    """Return a complete decision table for one prior. Columns are W, D, E."""
    p = fit["prior"][k]

    def weight(y, h):
        v = p if y == actor else 1 - p
        if likelihood is not None:
            return v * likelihood(y, h)
        w, d, e = h
        if w != "-":
            z = fit["witness"] if int(w) == y else 1 - fit["witness"]
            v *= z ** (2 if mode == "double" else 1)
        if "-" not in (d, e) and mode != "marginal":
            v *= 0.5 * (fit["parity"] if int(d) ^ int(e) == y else 1 - fit["parity"])
        else:
            v *= 0.5 ** (2 - h[1:].count("-"))
        return v

    @lru_cache(None)
    def state(h):
        a, b = weight(0, h), weight(1, h)
        y = actor if abs(a - b) < 1e-14 else int(b > a)
        return y, max(a, b) / (a + b), a + b

    @lru_cache(None)
    def decision(h):
        y, confidence, mass = state(h)
        value = confidence
        action = -1
        forced = dict(never=[], links=[1, 2], all=[0, 1, 2], dedup=[0], double=[0])
        if mode in forced:
            action = next((i for i in forced[mode] if h[i] == "-"), -1)
        else:
            for j, token in enumerate(h):
                if token != "-":
                    continue
                gain = -price
                for bit in (0, 1):
                    sub = observe(h, j, bit)
                    _, c, m = state(sub)
                    gain += m / mass * (c if mode == "greedy" else decision(sub)[3])
                if gain > value + 1e-12:
                    action, value = j, gain
        return action, y, round(confidence, 10), value

    return {
        s: list(decision(s)[:3])
        for s in map("".join, itertools.product("-01", repeat=3))
    }


def freeze():
    f = fit()
    tables = {
        mode: [solve(f, k, y, mode) for k in range(4) for y in range(2)]
        for mode in MODES
        if mode != "shift"
    }
    return dict(fit=f, tables=tables)


def run(policy, prior, mode, read):
    (a, verb, b), margin = prior
    k = int(np.searchsorted(policy["fit"]["cuts"], margin))
    table = policy["tables"]["joint" if mode == "shift" else mode][2 * k + int(a > b)]
    h = EMPTY
    log = []
    while True:
        j, y, conf = table[h]
        if j < 0:
            break
        bit = read(j)
        h = observe(h, j, bit)
        log.append([j, int(bit)])
    left, right = sorted((a, b), reverse=bool(y))
    return dict(verified=False, proposal=[left, verb, right], paid=log, confidence=conf)


if __name__ == "__main__":
    policy = freeze()
    file = ROOT / "policy.json"
    if sys.argv[1:] == ["save"]:
        data.save(file, policy)
    else:
        assert policy == data.read(file)
    print(policy["fit"])
