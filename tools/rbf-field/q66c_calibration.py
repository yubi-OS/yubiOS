"""Retrospective risk screen using only Q66c public menus and deliveries."""

import argparse
from math import ceil, log, log1p

import numpy as np
from q53_data import load, save
from q55b_generate import parse
from q66c_inventory import recount
from q66c_measure import ballot, delivered
from q66c_scenarios import TRIAL
from scipy.stats import beta

RESULT = TRIAL.parent / "calibration.json"
COSTS = (1, 2, 4, 8, 16, 32, 64, 128)
ALPHA = 0.05
TARGET = 0.20
SEED = 66254


def upper(harms, n, tail):
    """One-sided exact binomial inversion, rounded upward for reporting."""
    if not 0 < tail < 1 or not 0 <= harms <= n or not n:
        raise ValueError("invalid binomial parameters")
    if harms == n:
        return 1.0
    return ceil(beta.isf(tail, harms + 1, n - harms) * 1e12) / 1e12


def split(rows):
    pairs = {}
    for i, r in enumerate(rows):
        f = r["fact"]
        pair = tuple(sorted([f["actor"], f["recipient"]]))
        block = r["block"]
        if block != i // 80 or pairs.setdefault(block, pair) != pair:
            raise ValueError("invalid block")
    if len(rows) != 5120 or len(set(pairs.values())) != 64:
        raise ValueError("participant pair collision")
    blocks = np.random.default_rng(SEED).permutation(64)
    return blocks[:32], blocks[32:]


def measure(old, alternative, change, blocks):
    old, alternative, change = [
        v.reshape(64, 80)[blocks] for v in (old, alternative, change)
    ]
    harm = change & old & ~alternative
    repair = change & ~old & alternative
    return {
        "dyads": len(blocks),
        "harmed_dyads": int(harm.any(axis=1).sum()),
        "switches": int(change.sum()),
        "repairs": int(repair.sum()),
        "harms": int(harm.sum()),
        "baseline": int(old.sum()),
        "returns": int(np.where(change, alternative, old).sum()),
    }


def screen(old, alternative, probs, calibration):
    grid = []
    for cost in COSTS:
        row = measure(old, alternative, probs[:, 1] > cost * probs[:, 2], calibration)
        row["cost"] = cost
        row["upper"] = upper(row["harmed_dyads"], len(calibration), ALPHA / len(COSTS))
        grid.append(row)
    eligible = [
        r for r in grid if r["upper"] <= TARGET and r["returns"] > r["baseline"]
    ]
    # Prefer the higher cost for tied returns. None means keep the original.
    selected = (
        max(eligible, key=lambda r: (r["returns"], r["cost"]))["cost"]
        if eligible
        else None
    )
    return grid, selected


def evaluate():
    rows = load(TRIAL / "reports-gold.json")
    probes = load(TRIAL / "open-gold.json")
    calibration, stress = split(rows)
    accepted = recount(load(TRIAL / "support.json"))
    if len(probes) != 160 or any(len(v) != 5280 for v in accepted.values()):
        raise ValueError("unexpected support panel")
    frames = list(map(parse, load(TRIAL / "captions.json")))
    returns = {
        int(k): delivered(d, frames[int(k)])[1]
        for k, d in load(TRIAL / "delivery.json").items()
    }
    with np.load(TRIAL / "differences.npz", allow_pickle=False) as saved:
        offsets = saved["direct"]
    probs, old, alt = [], [], []
    issued = []
    for i, (r, order) in enumerate(
        zip(rows + probes, load(TRIAL / "orders.json"), strict=True)
    ):
        if bool(order) != bool(accepted["no_filter"][i]):
            raise ValueError("route drift")
        menu = ballot(order, frames, offsets) if order else {}
        truth = r["fact"]
        event = returns[menu["event"][1]] if order else None
        issued.append((event is not None, event == truth))
        if i < len(rows):
            if not order:
                raise ValueError("missing familiar menu")
            probs.append(order[3] or [1.0, 0.0, 0.0])
            old.append(returns[menu["original"][1]] == truth)
            alt.append(returns[menu["unconditional"][1]] == truth)
    old, alt, probs = map(np.array, (old, alt, probs))
    grid, chosen = screen(old, alt, probs, calibration)

    def stress_result(cost):
        change = (
            probs[:, 1] > cost * probs[:, 2] if cost is not None else np.zeros_like(old)
        )
        return measure(old, alt, change, stress)

    # Support controls reuse familiar participants, so remain outside the risk screen.
    out = {}
    present, correct = np.asarray(issued).T
    familiar = np.arange(len(issued)) < len(rows)
    known = np.array([False] * len(rows) + [r["kind"] == "known" for r in probes])
    for key in ("no_filter", "inventory"):
        output = present & np.asarray(accepted[key], bool)
        out[key] = {}
        for group, mask in (
            ("familiar", familiar),
            ("known", known),
            ("unavailable", ~(known | familiar)),
        ):
            out[key][group] = {
                "n": int(mask.sum()),
                "issued": int((mask & output).sum()),
                "incorrect": int((mask & output & ~correct).sum()),
            }
    return {
        "seed": SEED,
        "alpha": ALPHA,
        "target": TARGET,
        "costs": list(COSTS),
        "zero_harm_floor": upper(0, len(calibration), ALPHA / len(COSTS)),
        "zero_harm_pairs_for_10pct": ceil(log(ALPHA / len(COSTS)) / log1p(-0.10)),
        "calibration": grid,
        "selected_cost": chosen,
        "stress": {"selected": stress_result(chosen), "q66c": stress_result(2)},
        "support": out,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    result = evaluate()
    if parser.parse_args().write:
        save(RESULT, result)
    elif result != load(RESULT):
        raise ValueError("calibration drift")
    print(result)
