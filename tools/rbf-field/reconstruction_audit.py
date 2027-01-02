"""Offline arithmetic and provenance checks for the reconstruction study."""

import json, hashlib, sys
from pathlib import Path
import numpy as np
from fact_checks import controls, score
from integration_data import get, c
from ordered_score import cards_idx
from bridge_panel import f1
from ordered_reader import output


def audit():
    path = c.ROOT / "reconstruction"
    metrics = get("reconstruction/metrics.json")
    assert metrics["controls"] == controls()
    rows, _, ref, te = c.bank()
    cards = get("grounded/cards.json")

    def verify(lines, arm):
        assert len(lines) == len(te)
        assert metrics[arm]["cards"]["support"] == score(
            cards, [lines[j] for j in cards_idx()]
        )
        a = [f1(rows[i]["text"], v) for i, v in zip(te, lines, strict=True)]
        np.testing.assert_allclose(np.mean(a), metrics[arm]["field"]["f1"])
        return np.array(a)

    original = verify(get("conditioning/E.json")["direct"]["field"], "Q39E")
    assert len(original) == 254
    meta = get("reconstruction/training.json")
    if "external.json" in meta["training"]:
        ext = meta["training"]["external.json"]
        assert ext["n"] == ext["examples"] == 50000 and ext["tokens"] > 50000
    for name, v in meta["training"].items():
        if name.endswith("correct.json") or name.endswith("adapt.json"):
            assert v["examples"] == 1252 and v["maxLength"] > 40
    if "34245/correct0" in metrics:
        new = verify(get("reconstruction/first.json")[:254], "34245/correct0")
        for k in [1, 2, 3]:
            if "feedback" + str(k) in metrics:
                lines = get(f"reconstruction/returned{k}.json")
                assert len(lines) == 84
                assert (
                    score(cards, lines[:24])
                    == metrics["feedback" + str(k)]["cards"]["support"]
                )
        diff = new - original
        interval = np.quantile(
            np.random.default_rng(342).choice(diff, (10000, len(te))).mean(1),
            [0.025, 0.975],
        )
        print("field F1 delta", diff.mean(), "interval", interval)
    for panel in get("reconstruction/penalty.json").values():
        for item in panel.values():
            assert (
                item["correct"]
                == panel["baseline"]["correct"] + item["repaired"] - item["lost"]
            )
    ctr = get("reconstruction/window.json")
    assert len(ctr["decoder"]["rows"]) == 16
    for v in ctr["tokenModel"]["spectra"].values():
        assert len(v) == 6 and all(0 <= s["leak"] <= 1 for s in v)
    verify_additions(path, rows, te, metrics, cards)
    print("Reconstruction control and classification checks passed")


def verify_additions(path, rows, te, metrics, cards):
    from fact_checks import bindings
    from semantic_trials import numeric
    from semantic_gate import audit as gate
    from geometry_audit import walsh_all

    q = np.arange(-32, 32, dtype=np.int64).reshape(4, 16)
    assert np.array_equal(q, walsh_all(walsh_all(q), True))
    trials = get("reconstruction/trials.json")
    assert trials["verified"]["permutations"] == 576
    nums = numeric()
    assert trials["dense"]["anySupported"] == sum(
        any(bindings(s, a) == "supported" for s in t)
        for t, a in zip(trials["outputs"], nums, strict=True)
    )
    for a in get("reconstruction/paired.json")["queues"]:
        v = a["historychain"][0]
        assert all(
            score == v + recovered - lost for score, recovered, lost in a.values()
        )
    for filename in ["patch", "return-patch"]:
        p = get("reconstruction/" + filename + ".json")
        signed = np.asarray(p["signed"])
        assert signed.shape == (11, 24)
        np.testing.assert_allclose(signed[0], signed[2], atol=1e-4)
        assert (signed > 0).sum(1).tolist() == p["positive"]
    comparison = get("reconstruction/compare.json")
    assert comparison["exposure"]["overlap"] == 0
    archive = get("integration/seed-audit.json")["bySeed"]
    assert len(comparison["arms"]) == 9
    idx = cards_idx()
    for name, arm in comparison["arms"].items():
        y = arm["answers"]
        assert len(y) == 24 and score(cards, y) == arm["support"]
        F = [f1(rows[te[i]]["text"], s) for i, s in zip(idx, y)]
        np.testing.assert_allclose(np.mean(F), arm["f1"])
        if name.startswith("Q39E_"):
            original = archive[name.split("_")[1]]["E"]["f1"]
            np.testing.assert_allclose(np.array(original)[idx], F)
        else:
            np.testing.assert_allclose(metrics[name]["cards"]["f1"], arm["f1"])
    decision = get("reconstruction/decision.json")
    assert gate(path) == decision
    for sample in get("reconstruction/geometry.json")["nearestReference"].values():
        assert sample["certified"] + sample["changed"] <= 254


if __name__ == "__main__":
    audit()
