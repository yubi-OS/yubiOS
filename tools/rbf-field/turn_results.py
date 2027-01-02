"""Join the sealed choices and returns, then run retrospective controls."""

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from nexus_field import digest, digest_text, load, read
from nexus_replay import require
from powers_phase import signal
from powers_results import verify
from q55b_generate import parse
from turn_field import ORIGINAL, crossings, inputs
from turn_panel import check
from turn_read import ARMS, readout


def endpoints(hit):
    cube = hit.reshape(64, 2, 2, 2)
    return {
        "correct": int(hit.sum()),
        "both": int(cube.all(1).sum()),
        "blocks": int(cube.all((1, 2, 3)).sum()),
        "partitions": cube.reshape(2, 32, 8).sum((1, 2)).tolist(),
        "cells": cube.reshape(2, 32, 2, 4).sum((1, 2)).tolist(),
    }


def draws():
    return np.random.default_rng(271230).integers(32, size=(20000, 2, 32)) + np.array(
        [[0], [32]]
    )


def compare(hit, base, resample):
    change = hit.astype(int) - base.astype(int)
    sums = change.reshape(64, 8).sum(1)
    boots = sums[resample].sum((1, 2)) / 512
    return {
        "repairs": int((change == 1).sum()),
        "harms": int((change == -1).sum()),
        "interval": np.quantile(boots, [0.025, 0.975]).tolist(),
        "delta": float(change.mean()),
        "partition_delta": (sums.reshape(2, 32).sum(1) / 256).tolist(),
        "gained_blocks": int((sums > 0).sum()),
        "lost_blocks": int((sums < 0).sum()),
    }


def diagnose(scores):
    # Positive means the earlier name is predicted as actor. Opposite
    # observations are available here, never in turn_select.Projected.
    x = scores.reshape(64, 2, 4)
    b = (x[:, 0] + x[:, 1]) / 2
    s = (x[:, 0] - x[:, 1]) / 2
    valid = s > abs(b)
    require(np.array_equal(valid, (x[:, 0] > 0) & (x[:, 1] < 0)), "gap decomposition")
    spectral = signal(x[:, :, [0, 1, 3, 2]])
    return {
        "both": int(valid.sum()),
        "mean_abs_bias": float(abs(b).mean()),
        "mean_separation": float(s.mean()),
        "nonpositive": int((s <= 0).sum()),
        "positive_overwhelmed": int(((s > 0) & ~valid).sum()),
        "cosine": spectral["truth_cosine"],
        "odd_share": spectral["position"]["c8_odd_share"],
        "pure_share": spectral["position"]["walsh_share"]["role"],
        "flipped_hits": spectral["alternating_flip_hits"],
    }


def threshold(g):
    t = crossings(inputs(g, ORIGINAL), np.diff(np.exp2(np.arange(15) / 2)))
    return np.quantile(np.exp(t), [0.05, 0.5, 0.95]).tolist()


def evaluate(root):
    verify(root)
    check_panel = load(root / "panel.json")
    check(check_panel)
    require(
        digest(root / "head.json") == load(root / "cycle-lock.json")["head"],
        "changed head",
    )
    obs, picks, gaps = readout(root, controls=True)
    selected, returned = load(root / "selected.json"), load(root / "received.json")
    keys = [digest_text(r["text"]) for r in check_panel]
    position = {o["key"]: j for j, o in enumerate(obs)}
    require(
        len(position) == len(obs) == 512
        and set(position) == set(selected) == set(keys),
        "coverage",
    )
    require(
        {s for arm in selected.values() for s in arm.values()} == set(returned),
        "delivery coverage",
    )
    ix = np.array([position[k] for k in keys])
    role = np.zeros((512, 9), bool)
    fact = role.copy()
    sign = np.zeros(512)
    valid = np.zeros(512, bool)
    delivery = {arm: Counter() for arm in ARMS}
    for i, r in enumerate(check_panel):
        key = keys[i]
        first, rev, verb, neg = obs[ix[i]]["frames"]
        require(
            rev == dict(first, actor=first["recipient"], recipient=first["actor"])
            and verb != first
            and dict(verb, verb=first["verb"]) == first
            and neg == dict(first, negative=not first["negative"]),
            "invalid frames",
        )
        options = [first] * 5 + [rev, verb, neg, first]
        target = r["gold"]
        for j, o in enumerate(options):
            role[i, j] = (o["actor"], o["recipient"]) == (
                target["actor"],
                target["recipient"],
            )
            fact[i, j] = o == target
        valid[i] = role[i].any()
        sign[i] = 1 if first["actor"] < first["recipient"] else -1
        require(set(selected[key]) == set(ARMS), "arm drift")
        for arm in ARMS:
            text = selected[key][arm]
            out = returned[text]["text"]
            frame = options[picks[arm][ix[i]]]
            require(parse(text) == frame, "changed selection")
            back = parse(out)
            delivery[arm].update(
                same_string=text == out,
                same_frame=back == frame,
                returned_correct=back == target,
                persisted_wrong=frame == back and back != target,
                harms=frame == target and back != target,
                repairs=frame != target and back == target,
            )
    hits = {}
    controls = {}
    for name, idx in picks.items():
        rows = np.arange(len(ix))
        hits[name] = {"role": role[rows, idx[ix]], "fact": fact[rows, idx[ix]]}
        controls[name] = {k: int(v.sum()) for k, v in hits[name].items()}
        controls[name]["ties"] = int((abs(gaps[name]) <= 1e-12).sum())
        controls[name]["different_from_projected"] = int(
            (idx != picks["projected"]).sum()
        )
    arms = {}
    for arm in ARMS:
        result = {k: endpoints(v) for k, v in hits[arm].items()}
        result["delivery"] = dict(delivery[arm])
        if valid.all():
            result["signal"] = diagnose(gaps[arm][ix] * sign)
        arms[arm] = result
    d = draws()
    comparisons = {
        a: {k: compare(hits["projected"][k], v, d) for k, v in hits[a].items()}
        for a in ARMS[:2]
    }
    passed = all(
        c["interval"][0] > 0 and min(c["partition_delta"]) >= 0
        for dual in comparisons.values()
        for c in dual.values()
    )
    sensitivity = {}
    for prefix in ("field", "corrected"):
        for gain in ("0", "0.5", "1"):
            path = f"{prefix}_original_{gain}_"
            sensitivity[path.rstrip("_")] = int(
                ((picks[path + "1"] == 5) != (picks[path + "8"] == 5)).sum()
            )
    return {
        "participants": int(valid.sum()),
        "available": int(fact.any(1).sum()),
        "available_by_partition": fact.any(1).reshape(2, -1).sum(1).tolist(),
        "arms": arms,
        "comparisons": comparisons,
        "passed": passed,
        "controls": controls,
        "prior_switches": sensitivity,
        "threshold_p05_p50_p95": threshold(read(root)),
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    (root / "results.json").write_text(
        json.dumps(evaluate(root), allow_nan=False, indent=2, sort_keys=True) + "\n"
    )
